#!/usr/bin/env python3
"""Rehearse local Sigstore services inside a loopback-only network namespace."""

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.request import urlopen

import e0
import e2
from e2_policy import COSIGN_SHA256, IDENTITY, ISSUER

FULCIO = "http://127.0.0.1:58080"
REKOR = "http://127.0.0.1:53000"
CT = "http://127.0.0.1:56962"
TSA = "http://127.0.0.1:53003/api/v1/timestamp"
TOOL_DIGESTS = {
    "fulcio-linux-amd64": "553aadc78ce9970e3fd97185eced784a04c9ccbb92a3b1a55c9430ed881161a6",
    "rekor-server-posix-linux-amd64": "b5149e30c6c61327935a3ca8b08b475786e30d41b2ea7b5de8a5b6edf2f6540c",
    "timestamp-server-linux-amd64": "e227d841f8d32e7dc2ecf5934db7e4b69caf0913f54ef75c70efb9921bdea263",
}


def run(*args, input_bytes=None):
    result = subprocess.run(
        [str(arg) for arg in args], input=input_bytes, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, check=False,
    )
    if result.returncode:
        raise RuntimeError(f"{Path(args[0]).name} failed: {result.stderr.decode(errors='replace')[-1200:]}")
    return result.stdout


def b64(value):
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode()


def write(path, content):
    path.write_text(content, encoding="utf-8")
    path.chmod(0o600)


def wait(url, processes, root):
    for _ in range(120):
        for name, process in processes:
            if process.poll() is not None:
                log = (root / f"{name}.log").read_text(encoding="utf-8", errors="replace")
                hints = [phrase for phrase in (
                    "flag provided but not defined", "no such file or directory",
                    "permission denied", "invalid argument", "address already in use",
                    "failed to create", "failed to load", "failed to parse", "invalid origin",
                    "must be", "not a directory", "not found", "error loading",
                ) if phrase in log.lower()]
                safe_lines = [
                    line[:300] for line in log.splitlines()[-8:]
                    if not any(term in line.lower() for term in
                               ("private", "secret", "password", "token", "credential", "key", "begin "))
                ]
                raise RuntimeError(f"{name} exited with status {process.returncode}; diagnostic markers: {hints}; log: {safe_lines}")
        try:
            with urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return
        except OSError:
            time.sleep(0.25)
    raise RuntimeError(f"service did not become ready: {url}")


def stop_services(processes, timeout=20):
    forced = []
    for _, process in reversed(processes):
        if process.poll() is None:
            process.terminate()
    for name, process in reversed(processes):
        try:
            process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=10)
            forced.append(name)
    return forced


def main(args):
    bin_dir = args.tools_dir.resolve(strict=True)
    cosign = args.cosign.resolve(strict=True)
    expected = dict(TOOL_DIGESTS)
    expected["posix"] = args.ct_sha256
    for name, digest in expected.items():
        if hashlib.sha256((bin_dir / name).read_bytes()).hexdigest() != digest:
            raise RuntimeError(f"tool checksum mismatch: {name}")
    if hashlib.sha256(cosign.read_bytes()).hexdigest() != COSIGN_SHA256:
        raise RuntimeError("tool checksum mismatch: cosign")

    if (args.package_dir is None) != (args.export_dir is None):
        raise ValueError("--package-dir and --export-dir must be supplied together")
    package_dir = args.package_dir.resolve(strict=True) if args.package_dir else None
    export_dir = args.export_dir.absolute() if args.export_dir else None
    if export_dir is not None:
        if export_dir.exists() or export_dir.is_symlink():
            raise ValueError("export directory already exists")
        if not export_dir.parent.is_dir():
            raise ValueError("export directory parent must exist")

    ip = shutil.which("ip")
    if ip is None:
        raise RuntimeError("iproute2 is required")
    if args.parent_netns_fd is None:
        unshare = shutil.which("unshare")
        if unshare is None:
            raise RuntimeError("unshare is required")
        parent_ns = os.open("/proc/self/ns/net", os.O_RDONLY)
        os.set_inheritable(parent_ns, True)
        environment = {"HOME": tempfile.gettempdir(), "PATH": os.defpath + ":/usr/sbin", "LANG": "C"}
        command = [
            unshare, "--user", "--map-root-user", "--net", sys.executable, str(Path(__file__).resolve()),
            "--tools-dir", str(bin_dir), "--cosign", str(cosign),
            "--ct-sha256", args.ct_sha256, "--parent-netns-fd", str(parent_ns),
        ]
        if package_dir is not None:
            command.extend(["--package-dir", str(package_dir), "--export-dir", str(export_dir)])
        os.execve(unshare, command, environment)

    parent_ns = os.fstat(args.parent_netns_fd).st_ino
    if os.readlink(f"/proc/self/fd/{args.parent_netns_fd}") != f"net:[{parent_ns}]":
        raise RuntimeError("invalid parent network namespace descriptor")
    os.close(args.parent_netns_fd)
    if os.stat("/proc/self/ns/net").st_ino == parent_ns:
        raise RuntimeError("network namespace was not isolated")
    run(ip, "link", "set", "lo", "up")
    links = json.loads(run(ip, "-j", "link", "show"))
    if [link["ifname"] for link in links] != ["lo"]:
        raise RuntimeError("network namespace has a non-loopback interface")
    if json.loads(run(ip, "-j", "route", "show")) or json.loads(run(ip, "-j", "-6", "route", "show")):
        raise RuntimeError("network namespace has non-loopback routes")
    print("Network namespace: loopback only", flush=True)

    os.umask(0o077)
    processes = []
    server_stopped = False
    with tempfile.TemporaryDirectory(prefix="e2-prototype-") as folder:
        root = Path(folder)
        os.environ["HOME"] = str(root)
        if package_dir is None:
            artifact_names = ("seed.txt", "artifact.txt")
            for name in artifact_names:
                write(root / name, f"Synthetic local Sigstore experiment: {name}.\n")
        else:
            artifact_names = (e0.INVENTORY_NAME, e0.ARCHIVE_NAME)
            e0.build(Path(__file__).resolve().parent / "fixtures" / "collection", root / "rebuilt")
            for name in artifact_names:
                source = package_dir / name
                if source.is_symlink() or not source.is_file():
                    raise ValueError(f"package input is not a regular file: {name}")
                if source.stat().st_size != (root / "rebuilt" / name).stat().st_size:
                    raise ValueError(f"package differs from synthetic fixture: {name}")
                data = source.read_bytes()
                if data != (root / "rebuilt" / name).read_bytes():
                    raise ValueError(f"package differs from synthetic fixture: {name}")
                (root / name).write_bytes(data)
        artifact_name = artifact_names[-1]
        artifact_bundle = artifact_name + ".sigstore.json"
        password = secrets.token_hex(24)
        write(root / "password", password)
        run("openssl", "req", "-new", "-x509", "-newkey", "ec",
            "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-days", "1",
            "-keyout", root / "ca-plain.key", "-out", root / "ca.pem",
            "-subj", "/O=Synthetic Lab/CN=Local Test CA",
            "-addext", "basicConstraints=critical,CA:TRUE",
            "-addext", "keyUsage=critical,keyCertSign,cRLSign")
        run("openssl", "pkcs8", "-topk8", "-in", root / "ca-plain.key",
            "-out", root / "ca.key", "-passout", f"file:{root / 'password'}")
        (root / "ca-plain.key").unlink()
        run("openssl", "genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048",
            "-out", root / "oidc.key")
        modulus = run("openssl", "rsa", "-in", root / "oidc.key", "-modulus", "-noout")
        public = run("openssl", "pkey", "-in", root / "oidc.key", "-pubout", "-text_pub", "-noout")
        if b"Exponent: 65537" not in public:
            raise RuntimeError("unexpected synthetic OIDC key exponent")
        n = bytes.fromhex(modulus.decode().strip().split("=", 1)[1])
        jwk = {"kty": "RSA", "kid": "local-test", "use": "sig", "alg": "RS256",
               "n": b64(n), "e": b64((65537).to_bytes(3, "big"))}

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/.well-known/openid-configuration":
                    payload = {"issuer": ISSUER, "jwks_uri": ISSUER + "/keys",
                               "id_token_signing_alg_values_supported": ["RS256"]}
                elif self.path == "/keys":
                    payload = {"keys": [jwk]}
                else:
                    self.send_error(404)
                    return
                body = json.dumps(payload).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_):
                pass

        server = HTTPServer(("127.0.0.1", 59090), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        now = int(time.time())
        claims = {
            "iss": ISSUER, "aud": "sigstore", "sub": "repo:synthetic-lab/synthetic-repo:ref:refs/tags/demo",
            "iat": now, "exp": now + 600, "sha": "a" * 40, "event_name": "push",
            "repository": "synthetic-lab/synthetic-repo", "workflow": "synthetic",
            "ref": "refs/tags/demo", "job_workflow_ref": "synthetic-lab/synthetic-repo/.github/workflows/test.yml@refs/tags/demo",
            "job_workflow_sha": "a" * 40, "runner_environment": "self-hosted",
            "repository_id": "100", "repository_owner": "synthetic-lab", "repository_owner_id": "200",
            "repository_visibility": "public", "workflow_ref": "synthetic-lab/synthetic-repo/.github/workflows/test.yml@refs/tags/demo",
            "workflow_sha": "a" * 40, "run_id": "300", "run_attempt": "1",
        }
        header = b64(json.dumps({"alg": "RS256", "kid": "local-test", "typ": "JWT"}, separators=(",", ":")).encode())
        payload = b64(json.dumps(claims, separators=(",", ":")).encode())
        signing_input = f"{header}.{payload}".encode()
        signature = run("openssl", "dgst", "-sha256", "-sign", root / "oidc.key", input_bytes=signing_input)
        write(root / "token", f"{header}.{payload}.{b64(signature)}")
        write(root / "fulcio-identity.json", json.dumps({"OIDCIssuers": {
            ISSUER: {"IssuerURL": ISSUER, "ClientID": "sigstore", "Type": "github-workflow"}
        }}))
        write(root / "fulcio-server.json", json.dumps({"fileca-key-passwd": password}))
        run("openssl", "ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", root / "ct.key")
        run("openssl", "ec", "-in", root / "ct.key", "-pubout", "-out", root / "ct.pub")
        run("openssl", "ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", root / "rekor.key")
        run("openssl", "pkey", "-in", root / "rekor.key", "-pubout", "-out", root / "rekor.pub")

        def start(name, args):
            log = (root / f"{name}.log").open("wb")
            process = subprocess.Popen([str(arg) for arg in args], stdout=log, stderr=subprocess.STDOUT)
            log.close()
            processes.append((name, process))

        try:
            start("ct", [bin_dir / "posix", "--http_endpoint=127.0.0.1:56962",
                         f"--storage_dir={root / 'ct-data'}", f"--roots_pem_file={root / 'ca.pem'}",
                         "--origin=//127.0.0.1:56962", f"--private_key={root / 'ct.key'}",
                         "--checkpoint_interval=1s", "--antispam_mem_table_size=8388608"])
            start("rekor", [bin_dir / "rekor-server-posix-linux-amd64", "serve",
                            "--http-port=53000", "--grpc-port=53001", "--http-metrics-port=53002",
                            "--hostname=127.0.0.1", f"--storage-dir={root / 'rekor-data'}",
                            f"--signer-filepath={root / 'rekor.key'}", "--checkpoint-interval=1s"])
            start("tsa", [bin_dir / "timestamp-server-linux-amd64", "serve", "--host=127.0.0.1",
                          "--port=53003", "--timestamp-signer=memory",
                          "--disable-ntp-monitoring", "--log-type=prod"])
            wait(REKOR + "/healthz", processes, root)
            wait(TSA + "/certchain", processes, root)
            with urlopen(TSA + "/certchain", timeout=5) as response:
                write(root / "tsa-chain.pem", response.read().decode())
            start("fulcio", [bin_dir / "fulcio-linux-amd64", "serve", "--ca=fileca",
                             "--host=127.0.0.1", "--port=58080", "--grpc-host=127.0.0.1",
                             "--grpc-port=58081", "--metrics-port=58082",
                             f"--config={root / 'fulcio-server.json'}",
                             f"--config-path={root / 'fulcio-identity.json'}",
                             f"--fileca-cert={root / 'ca.pem'}", f"--fileca-key={root / 'ca.key'}",
                             f"--ct-log-url={CT}", f"--ct-log-public-key-path={root / 'ct.pub'}",
                             "--oidc-allowed-cidrs=127.0.0.1/32", "--log_type=prod"])
            wait(FULCIO + "/api/v2/trustBundle", processes, root)
            start_time = "2024-01-01T00:00:00Z"
            run(cosign, "trusted-root", "create",
                f"--fulcio=url={FULCIO},certificate-chain={root / 'ca.pem'},start-time={start_time}",
                f"--rekor=url={REKOR},public-key={root / 'rekor.pub'},start-time={start_time},origin=127.0.0.1",
                f"--ctfe=url={CT},public-key={root / 'ct.pub'},start-time={start_time}",
                f"--tsa=url={TSA},certificate-chain={root / 'tsa-chain.pem'}",
                "--out", root / "trusted-root.json")
            run(cosign, "signing-config", "create",
                f"--fulcio=url={FULCIO},api-version=1,start-time={start_time},operator=local-test",
                f"--rekor=url={REKOR},api-version=2,start-time={start_time},operator=local-test",
                f"--oidc-provider=url={ISSUER},api-version=1,start-time={start_time},operator=local-test",
                f"--tsa=url={TSA},api-version=1,start-time={start_time},operator=local-test",
                "--rekor-config=ANY", "--tsa-config=ANY", "--out", root / "signing-config.json")
            for name in artifact_names:
                run(cosign, "sign-blob", "--yes", "--oidc-disable-ambient-providers",
                    "--identity-token", root / "token", "--trusted-root", root / "trusted-root.json",
                    "--signing-config", root / "signing-config.json",
                    "--bundle", root / (name + ".sigstore.json"), root / name)

            unsafe = root / "unsafe"
            unsafe.mkdir()
            unsafe_data = b"synthetic path traversal fixture\n"
            unsafe_name = "../outside.txt"
            entry_info = zipfile.ZipInfo(unsafe_name)
            entry_info.create_system = 3
            entry_info.external_attr = (stat.S_IFREG | 0o644) << 16
            with zipfile.ZipFile(unsafe / e0.ARCHIVE_NAME, "w") as archive:
                archive.writestr(entry_info, unsafe_data)
            unsafe_inventory = {
                "format": e0.FORMAT,
                "artifact": {"name": e0.ARCHIVE_NAME, "sha256": e0.digest((unsafe / e0.ARCHIVE_NAME).read_bytes())},
                "entries": [{"path": unsafe_name, "size": len(unsafe_data), "sha256": e0.digest(unsafe_data)}],
            }
            write(unsafe / e0.INVENTORY_NAME, json.dumps(unsafe_inventory))
            for name in (e0.INVENTORY_NAME, e0.ARCHIVE_NAME):
                run(cosign, "sign-blob", "--yes", "--oidc-disable-ambient-providers",
                    "--identity-token", root / "token", "--trusted-root", root / "trusted-root.json",
                    "--signing-config", root / "signing-config.json",
                    "--bundle", unsafe / (name + ".sigstore.json"), unsafe / name)

            bundle = json.loads((root / artifact_bundle).read_text())
            material = bundle["verificationMaterial"]
            entry = material["tlogEntries"][0]
            proof = entry["inclusionProof"]
            if int(proof["treeSize"]) < 2 or not proof["hashes"]:
                raise RuntimeError("expected a nontrivial Rekor inclusion proof")
            if not material["timestampVerificationData"]["rfc3161Timestamps"]:
                raise RuntimeError("missing RFC 3161 timestamp")

            def verify(artifact=artifact_name, evidence=artifact_bundle,
                       trust="trusted-root.json", identity=IDENTITY, issuer=ISSUER):
                return subprocess.run(
                    [str(cosign), "verify-blob", "--use-signed-timestamps",
                     "--trusted-root", str(root / trust), "--bundle", str(root / evidence),
                     "--certificate-identity", identity, "--certificate-oidc-issuer", issuer,
                     str(root / artifact)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
                )

            write(root / "altered.txt", "Synthetic modified artifact.\n")
            corrupted = json.loads(json.dumps(bundle))
            corrupted["verificationMaterial"]["tlogEntries"][0]["inclusionProof"]["checkpoint"]["envelope"] += "invalid"
            write(root / "bad-checkpoint.json", json.dumps(corrupted))
            corrupted = json.loads(json.dumps(bundle))
            hashes = corrupted["verificationMaterial"]["tlogEntries"][0]["inclusionProof"]["hashes"]
            original_hash = bytearray(base64.b64decode(hashes[0]))
            original_hash[0] ^= 1
            hashes[0] = base64.b64encode(original_hash).decode()
            write(root / "bad-proof.json", json.dumps(corrupted))
            corrupted = json.loads(json.dumps(bundle))
            corrupted["verificationMaterial"]["tlogEntries"] = []
            write(root / "missing-log.json", json.dumps(corrupted))
            corrupted = json.loads(json.dumps(bundle))
            corrupted["verificationMaterial"].pop("timestampVerificationData")
            write(root / "missing-timestamp.json", json.dumps(corrupted))
            trusted = json.loads((root / "trusted-root.json").read_text())
            trusted["ctlogs"] = []
            write(root / "missing-ct-root.json", json.dumps(trusted))
            trusted = json.loads((root / "trusted-root.json").read_text())
            trusted["tlogs"] = []
            write(root / "missing-rekor-root.json", json.dumps(trusted))
            trusted = json.loads((root / "trusted-root.json").read_text())
            trusted["timestampAuthorities"] = []
            write(root / "missing-tsa-root.json", json.dumps(trusted))
            trusted = json.loads((root / "trusted-root.json").read_text())
            trusted["certificateAuthorities"] = []
            write(root / "missing-ca-root.json", json.dumps(trusted))
            write(root / "truncated.json", (root / artifact_bundle).read_text()[:100])

            cases = [
                ("valid offline bundle", {}, None),
                ("altered artifact", {"artifact": "altered.txt"}, "failed to verify signature"),
                ("wrong identity", {"identity": IDENTITY + "-wrong"}, "expected SAN value"),
                ("wrong issuer", {"issuer": ISSUER + "/wrong"}, "expected issuer value"),
                ("altered checkpoint", {"evidence": "bad-checkpoint.json"}, "unverified checkpoint signature"),
                ("altered inclusion proof", {"evidence": "bad-proof.json"}, "failed to verify log inclusion"),
                ("missing log entry", {"evidence": "missing-log.json"}, "not enough verified log entries"),
                ("missing signed timestamp", {"evidence": "missing-timestamp.json"}, "failed to verify timestamps"),
                ("missing CT trust", {"trust": "missing-ct-root.json"}, "failed to verify signed certificate timestamp"),
                ("missing Rekor trust", {"trust": "missing-rekor-root.json"}, "not enough verified log entries"),
                ("missing timestamp trust", {"trust": "missing-tsa-root.json"}, "failed to verify timestamps"),
                ("missing signing CA trust", {"trust": "missing-ca-root.json"}, "failed to verify leaf certificate"),
                ("truncated bundle", {"evidence": "truncated.json"}, "trusted-root only supported"),
            ]
            outcomes = []
            forced_shutdown = []
            for role in ("server", "client"):
                if role == "client":
                    forced_shutdown = stop_services(processes)
                    if forced_shutdown:
                        print("WARNING: forcibly stopped unresponsive test services:", ", ".join(forced_shutdown))
                    server.shutdown()
                    server_stopped = True
                for label, kwargs, expected_error in cases:
                    result = verify(**kwargs)
                    if (result.returncode == 0) != (expected_error is None):
                        raise RuntimeError(f"unexpected outcome for {role} {label}: {result.stderr.decode()[-800:]}")
                    if expected_error is not None and expected_error not in result.stderr.decode():
                        raise RuntimeError(f"unexpected rejection reason for {role} {label}: {result.stderr.decode()[-800:]}")
                    outcomes.append({"role": role, "case": label,
                                     "expected": "accept" if expected_error is None else "reject",
                                     "pass": True})
                    print(f"PASS: {role} {label} {'accepted' if expected_error is None else 'rejected'}")
                for name in artifact_names:
                    result = verify(artifact=name, evidence=name + ".sigstore.json")
                    if result.returncode:
                        raise RuntimeError(f"{role} verification failed for {name}: {result.stderr.decode()[-800:]}")
                unsafe_destination = root / f"unsafe-{role}"
                try:
                    e2.verify(cosign, root / "trusted-root.json",
                              e2.file_sha256(root / "trusted-root.json"),
                              unsafe / e0.ARCHIVE_NAME, unsafe / (e0.ARCHIVE_NAME + ".sigstore.json"),
                              unsafe / e0.INVENTORY_NAME, unsafe / (e0.INVENTORY_NAME + ".sigstore.json"),
                              unsafe_destination)
                except ValueError as error:
                    if "unsafe archive path" not in str(error) or unsafe_destination.exists():
                        raise
                else:
                    raise RuntimeError(f"{role} accepted a signed unsafe archive")
                outcomes.append({"role": role, "case": "signed unsafe archive",
                                 "expected": "reject", "pass": True})
                print(f"PASS: {role} signed unsafe archive rejected without installation")
            print("PASS: services stopped; all client checks used the isolated offline verifier")

            if export_dir is not None:
                write(root / "e2-isolated-results.json", json.dumps({
                    "experiment": "E2", "identity": "synthetic-local",
                    "services_stopped_before_client": True,
                    "forced_service_shutdown": forced_shutdown, "results": outcomes,
                }, indent=2) + "\n")
                public_names = ["trusted-root.json", "e2-isolated-results.json"]
                for name in artifact_names:
                    public_names.extend([name, name + ".sigstore.json"])
                private_values = [password.encode(), (root / "token").read_bytes()]
                for name in ("ca.key", "oidc.key", "ct.key", "rekor.key"):
                    pem = (root / name).read_bytes()
                    private_values.append(pem)
                    private_values.append(b"".join(line for line in pem.splitlines() if not line.startswith(b"-----")))
                public_data = {name: (root / name).read_bytes() for name in public_names}
                if any(secret in data for data in public_data.values() for secret in private_values):
                    raise ValueError("private test material found in export")
                export_dir.mkdir(mode=0o700)
                for name, data in public_data.items():
                    with (export_dir / name).open("xb") as target:
                        target.write(data)
                print("PASS: exported synthetic package, bundles and public trust root")
                print("Trust-root SHA-256:", hashlib.sha256(public_data["trusted-root.json"]).hexdigest())
        finally:
            try:
                forced = stop_services(processes)
                if forced:
                    print("WARNING: forcibly stopped unresponsive test services:", ", ".join(forced))
            finally:
                if not server_stopped:
                    server.shutdown()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tools-dir", type=Path, required=True)
    parser.add_argument("--cosign", type=Path, required=True)
    parser.add_argument("--ct-sha256", required=True)
    parser.add_argument("--package-dir", type=Path)
    parser.add_argument("--export-dir", type=Path)
    parser.add_argument("--parent-netns-fd", type=int, help=argparse.SUPPRESS)
    arguments = parser.parse_args()
    if not re.fullmatch(r"[a-f0-9]{64}", arguments.ct_sha256):
        parser.error("--ct-sha256 must be a lowercase SHA-256 digest")
    main(arguments)
