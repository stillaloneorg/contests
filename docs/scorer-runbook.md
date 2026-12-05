# Scorer runbook (kit solar-m061)

Fred runs these steps. Each step has a pass condition. A failure in steps 1 to 6 stops the run before any private data reaches the scoring machine. Commands are for Omarchy (Arch Linux). Run them from the repository root unless a step says otherwise.

Accounts on the scoring machine:

- `operator` alone reads the private drive, runs `prepare.py` and `score.py`, and keeps the repository clone.
- `runner` runs `sealed/run.py` and owns every entry container. It never reads the private drive.

Units: bytes unless a unit is named; times in seconds; memory in bytes as `kit.json` holds it.

## 1. Machine

The 2012 MacBook Pro (Intel i5-3230M, 2 cores, 4 threads, x86-64-v2, 7.6 GB RAM) with a fresh Omarchy, no browser sign-in, no SSH keys, no Git or cloud credentials and no password manager.

Create the two accounts once (they did not exist on 2026-12-04):

```sh
sudo useradd -m -s /bin/bash operator
sudo useradd -m -s /bin/bash runner
sudo passwd operator
sudo passwd runner
sudo usermod --add-subuids 100000-165535 --add-subgids 100000-165535 runner
sudo usermod --add-subuids 165536-231071 --add-subgids 165536-231071 operator
sudo loginctl enable-linger runner
```

Pass: for each of `operator` and `runner`, `ls -a ~/.ssh ~/.config/gh ~/.git-credentials ~/.local/share/keyrings 2>/dev/null` prints nothing.

## 2. No agent access

Pass: `command -v claude codex grok agy gemini` prints nothing; `systemctl is-enabled sshd` does not print `enabled`; no remote-desktop service runs (`systemctl list-units --type=service --state=running | grep -Ei 'vnc|rdp|anydesk|teamviewer|rustdesk'` prints nothing).

## 3. Guest network

First, from a device on the main network, confirm that a chosen device there answers on a known port and that the gateway's admin page answers. Write down both addresses.

Pass, from the scoring machine: `curl -sI https://soho.nascom.nasa.gov/ | head -1` answers; `curl -m 5 http://<main-network device>:<port>/` and `curl -m 5 http://<gateway admin address>/` both fail; `ip -4 addr show` shows an address in the guest range.

## 4. Code and trusted image

Update the kernel and Podman, then record their versions:

```sh
sudo pacman -Syu
sudo pacman -S --needed podman passt git
uname -r
podman --version
```

Reboot after a kernel update. Copy the repository by `git bundle` on a USB stick (no credentials on the machine). As `operator`:

```sh
git clone /run/media/operator/USB/contests.bundle ~/contests
cd ~/contests
git checkout <named commit>
git status --short
python -m venv ~/sa-venv
~/sa-venv/bin/pip install --no-cache-dir --require-hashes --only-binary=:all: -r sealed/requirements.lock
~/sa-venv/bin/python scorer/prepare.py kit kits/solar-m061
```

Pass: `git rev-parse HEAD` equals the named commit; `git status --short` prints nothing; `prepare.py kit` prints the expected `kit.sha256`.

As `runner`, make a second clone from the same bundle at `~/contests` and check out the same commit (the same pass condition). Log in as `runner` on a text console (Ctrl+Alt+F3) so that rootless Podman has a systemd user session. Then build the trusted image once, here, from `runner`'s clone:

```sh
podman build --pull=always -f sealed/Containerfile -t stillalone-trusted .
podman image inspect --format '{{.Id}}' stillalone-trusted
podman save --format oci-archive -o ~/trusted.oci stillalone-trusted
```

Record the image id as `sha256:<id>`. `freeze.json` carries it; the archive goes to the drive in step 7.

## 5. Runtime

Pass, as `runner`: `podman info --format json` shows `"rootless": true`, `"cgroupVersion": "v2"` and `cpu`, `memory` and `pids` in `cgroupControllers`; `ls /sys/fs/cgroup/user.slice/user-$(id -u).slice/user@$(id -u).service/memory.peak` exists; the probe suite passes on this machine against that image:

```sh
SA_TEST_TRUSTED_IMAGE=sha256:<id> ~/sa-venv/bin/python -m unittest tests.test_sealed_run -v
```

Every test must say `ok`; a `skipped` test is a failure here. `run.py` refuses with reason `private_mounted` while the private drive is mounted. Record the figures of task 2.4.

Check the six probes (network, writes, reads, processes, CPU and memory), effective CPU/memory/swap/task limits, concurrent result/log caps, `memory.peak`, `cpu.stat`, sampled `pids.current`, and removal by run label. The fixture must also load both OCI archives, rebuild the entry image with the same id and print `equal` on replay. A host without rootless Podman does not verify these controls. The test helper uses `SA_TEST_TRUSTED_IMAGE`; without it, it tries an offline build from `sealed/Containerfile`.

## 6. Review log

Review model: Muse Spark, `muse-spark-1.3`, read-only workspace with file-reading tools only (no shell).

Each review happens on the operator's Mac, before any run of that entry (calibration included). The agent is confined to a folder holding only the entry and the public kit, reads with file-reading tools only (no shell, no interpreter) and answers with codes. The record travels with the bundle. Free-text notes and dates stay in the operator's private notes.

| Entry SHA-256 | Verdict | Reason code | Model | Version |
| --- | --- | --- | --- | --- |
| `ad10ecf207cfd9c9aa67a0c0ab05f149a5b01c28e91cfb9a712f9ce88f3e4818` (incumbent, entry A) | approved | none | Muse Spark | muse-spark-1.3 |

## Review checklist

The reviewer reads `detect.py` and the public kit and answers `approved` or `refused` with one reason code. It refuses for the first of these it finds:

- `embedded_data`: embedded answers, tables of positions or dates, or data blobs.
- `obfuscation`: concealed or obfuscated code, encoded strings, `exec`, `eval`, `compile`, `__import__`, `marshal`, `pickle` or `ctypes`.
- `network`: network, socket or DNS use.
- `file_access`: file access outside `DAYDIR`, `OUT.json` and its own scratch under `TMPDIR`.
- `processes`: subprocesses, or threads or processes beyond one.
- `resources`: deliberate resource abuse.
- `interface`: any deviation from `python detect.py DAYDIR OUT.json` and the output fields `day` and `candidates` (`frames`, `xy`, `score`).

Otherwise it answers `approved` with reason code `none`. The record is `review.json`, exactly `{"entry_sha256", "verdict", "reason_code", "model", "model_version", "checklist"}`. `checklist` is the SHA-256 of the bytes of this section, from the line `## Review checklist` up to and excluding the next line that starts with `## `.

## 7. Prepare, run, score, replay

Use a commit whose `kit.json` limits are final: a refreeze (task 8.2) is merged first.

Prepare, as `operator`, with the drive mounted at `/run/media/operator/PRIVATE` (ext4, owned by `operator`, mode 700) and the runner's folder at `/home/runner/set` (created by `runner`, group-writable to `operator` for this step only):

```sh
~/sa-venv/bin/python scorer/prepare.py freeze --kit kits/solar-m061 --entry <entry>/detect.py --review <entry>/review.json --trusted-image sha256:<id> --private /run/media/operator/PRIVATE/<set>
~/sa-venv/bin/python scorer/prepare.py draw --kit kits/solar-m061 --private /run/media/operator/PRIVATE/<set> --runner /home/runner/set --units 20 --planted <K> --plants <MIN> <MAX>
cp ~runner/trusted.oci /run/media/operator/PRIVATE/<set>/trusted.oci
```

`K`, `MIN` and `MAX` are your private choice at each draw: at most half the units planted. They are recorded only in the key. The draw fetches about 300 MB, about 70 minutes.

Unmount the drive (`udisksctl unmount -b /dev/disk/by-uuid/<uuid>`). Pass: `findmnt -S UUID=<uuid>` prints nothing.

Run, as `runner`:

```sh
python3 sealed/run.py --entry <entry>/detect.py --review <entry>/review.json --set /home/runner/set --kit kits/solar-m061 --private-uuid <uuid> --run-id <run> --trusted-image sha256:<id> --results /home/runner/results/<run> --out /home/runner/results/<run>/record.json
podman ps -a -q
```

Pass: the second command prints nothing.

Mount the drive and score, as `operator`:

```sh
~/sa-venv/bin/python scorer/score.py --record /home/runner/results/<run>/record.json --key /run/media/operator/PRIVATE/<set>/key.json --candidates /home/runner/results/<run> --kit kits/solar-m061 --out /run/media/operator/PRIVATE/<set>/record.json
```

Save the entry image archive and the validated candidates to the drive: as `runner`, `podman save --format oci-archive -o ~/entry.oci <entry image id>`; as `operator`, copy it to `/run/media/operator/PRIVATE/<set>/entry.oci` and the run's `<unit>.json` files to `/run/media/operator/PRIVATE/<set>/candidates/`. The drive then holds `units/`, `freeze.json`, `set.json`, `key.json`, `candidates/`, `entries/`, `reviews/`, `trusted.oci` and `entry.oci`, which is all replay reads. Replay from a clean container:

```sh
~/sa-venv/bin/python scorer/replay.py /run/media/operator/PRIVATE/<set>/record.json /run/media/operator/PRIVATE/<set>
```

Pass: replay prints `equal`.

Replay first requires a clean clone at `scorer_commit`. It copies only packed units, `freeze.json` and `set.json` to a fresh runner folder, checks the key against `set.json` outside the containers and compares all fields except `measured` and `run_at`. The replay store remains mounted for re-scoring; replay supplies the nil UUID to the launcher's private-drive gate because the record contains no drive UUID. The normal scoring run must always supply the real private drive UUID. Entry image builds fix their creation timestamp and copied source metadata to zero so the image id can be reproduced.

## 8. Clean up

As `runner`: `podman rm -f --filter label=stillalone.run=<run>`, `podman rmi` the entry image, then empty `/home/runner/set` and `/home/runner/results`.

Pass: `podman ps -a -q` prints nothing and both folders are empty.

## 9. Independent replay

A second operator Fred authorises replays the record offline from the named commit and a copy of the drive, on their own x86-64 Linux machine with rootless Podman, after the code-path check of design D-14. Pass: replay prints `equal`. This, not Fred's own replay, is the reproduction row 32 waits for.

## Records

The full staging records (results, measurements, probe outputs) stay on the drive. This runbook receives only the public subset of design D-13 and the pass or fail of each step, by pull request.

| Run | Date | Kit SHA-256 | Set SHA-256 | Steps passed | Replay | Independent replay |
| --- | --- | --- | --- | --- | --- | --- |
