# Scorer runbook (kit solar-m061)

Fred runs these steps. Each step has a pass condition. A failure in steps 1 to 6 stops the run before any private data reaches the scoring machine. Commands are for Omarchy (Arch Linux). Run them from the repository root unless a step says otherwise.

Accounts on the scoring machine:

- `operator` alone reads the private drive, runs `prepare.py` and `score.py`, and keeps a repository clone. It runs no container.
- `runner` runs `sealed/run.py` and owns every entry container. It never reads the private drive; the drive is unplugged whenever an entry runs, replay included.
- The two accounts hand files to each other only through `/srv/sa`, owned by `root`, group `sa` (both accounts), mode `2770`. Neither reads the other's home.

Units: bytes unless a unit is named; times in seconds; memory in bytes as `kit.json` holds it.

Values you substitute: `<named commit>` (40 hex characters), `<id>` (the trusted image id from step 4), `<K>`, `<MIN>` and `<MAX>` (your private draw choices). Everything else is literal. Each block names the account that types it; log in as that account on a text console (Ctrl+Alt+F3 for `runner`, Ctrl+Alt+F4 for `operator`). Blocks that use `$SET`, `$D` or `$RUN` start by setting them.

## 1. Machine

The 2012 MacBook Pro (Intel i5-3230M, 2 cores, 4 threads, x86-64-v2, 7.6 GB RAM) with a fresh Omarchy, no browser sign-in, no SSH keys, no Git or cloud credentials and no password manager.

Create the two accounts and the hand-off folder once, from your own administrator account (they did not exist on 2026-12-04). On Omarchy `useradd` gives every new account a range of container user ids, even with `-K SUB_UID_COUNT=0` (seen on 2026-12-05). `runner` keeps the range `useradd` gave it, which overlaps no other account; the `sed` line removes `operator`'s range, which runs no container. Edit the files with `sed`: `usermod --del-subuids` refuses while `runner`'s lingering user manager runs.

```sh
sudo useradd -m -s /bin/bash operator
sudo useradd -m -s /bin/bash runner
sudo sed -i '/^operator:/d' /etc/subuid /etc/subgid
sudo passwd operator
sudo passwd runner
sudo loginctl enable-linger runner
sudo groupadd sa
sudo usermod -aG sa operator
sudo usermod -aG sa runner
sudo install -d -o root -g sa -m 2770 /srv/sa
```

Pass: for each of `operator` and `runner`, `ls -a ~/.ssh ~/.config/gh ~/.git-credentials ~/.local/share/keyrings 2>/dev/null` prints nothing; `grep -h '^operator:' /etc/subuid /etc/subgid` prints nothing; `grep -c '^runner:' /etc/subuid /etc/subgid` prints `/etc/subuid:1` and `/etc/subgid:1`; `for f in /etc/subuid /etc/subgid; do sort -t: -k2,2n "$f" | awk -F: -v f="$f" 'NR > 1 && $2 < e { print f ": overlap: " $0 } $2 + $3 > e { e = $2 + $3 }'; done` prints nothing; `id -nG operator` and `id -nG runner` each include `sa`; `stat -c '%U %G %a' /srv/sa` prints `root sa 2770`.

The private drive, once: plug it in, find its partition with `lsblk -o NAME,SIZE,LABEL,MOUNTPOINT`, then format it (this erases it) and give it to `operator`. Replace `sdX1` with the partition `lsblk` showed:

```sh
sudo mkfs.ext4 -L PRIVATE /dev/sdX1
sudo mount /dev/disk/by-label/PRIVATE /mnt
sudo chown operator:operator /mnt
sudo chmod 700 /mnt
sudo umount /mnt
```

From then on, `operator` mounts it with `udisksctl mount -b /dev/disk/by-label/PRIVATE` (it appears at `/run/media/operator/PRIVATE`) and removes it with `udisksctl unmount -b /dev/disk/by-label/PRIVATE`, then unplugs it.

## 2. No agent access

While the private drive is plugged in, no command whose output an AI agent reads may list or print anything from it.

Pass: `command -v claude codex grok agy gemini` prints nothing; `systemctl is-enabled sshd` does not print `enabled`; no remote-desktop service runs (`systemctl list-units --type=service --state=running | grep -Ei 'vnc|rdp|anydesk|teamviewer|rustdesk'` prints nothing).

## 3. Guest network

First, from a device on the main network, confirm that a chosen device there answers on a known port and that the gateway's admin page answers. Write down both addresses.

Pass, from the scoring machine: `curl -sI https://soho.nascom.nasa.gov/ | head -1` answers; `curl -m 5 http://<main-network device>:<port>/` and `curl -m 5 http://<gateway admin address>/` both fail; `ip -4 addr show` shows an address in the guest range.

## 4. Code and trusted image

Update the kernel and Podman, then record their versions, from your administrator account:

```sh
sudo pacman -Syu
sudo pacman -S --needed podman passt git python
uname -r
podman --version
python --version
```

Reboot after a kernel update. The lock holds wheels for Python 3.12 and 3.14 only: if `python --version` prints another minor version, stop. Copy the repository by `git bundle` on a USB stick (no credentials on the machine). As `operator`, with the stick mounted at `/run/media/operator/USB`:

```sh
cp /run/media/operator/USB/contests.bundle /srv/sa/contests.bundle
git clone /srv/sa/contests.bundle ~/contests
cd ~/contests
git checkout <named commit>
git status --short
python -m venv ~/sa-venv
~/sa-venv/bin/pip install --no-cache-dir --require-hashes --only-binary=:all: -r sealed/requirements.lock
~/sa-venv/bin/python scorer/prepare.py kit kits/solar-m061
```

Pass: `git rev-parse HEAD` equals the named commit; `git status --short` prints nothing; `prepare.py kit` prints the expected `kit.sha256`.

As `runner`, on its text console (so that rootless Podman has a systemd user session), make a second clone and venv from the same bundle, then build the trusted image once, here:

```sh
git clone /srv/sa/contests.bundle ~/contests
cd ~/contests
git checkout <named commit>
git status --short
python -m venv ~/sa-venv
~/sa-venv/bin/pip install --no-cache-dir --require-hashes --only-binary=:all: -r sealed/requirements.lock
podman build --pull=always -f sealed/Containerfile -t stillalone-trusted .
podman image inspect --format '{{.Id}}' stillalone-trusted
podman save --format oci-archive -o /srv/sa/trusted.oci stillalone-trusted
```

Pass: the same as for `operator`. Record the image id as `sha256:<id>` (the 64 hex characters `podman image inspect` printed). `freeze.json` carries it; the archive goes to the drive in step 7.

## 5. Runtime

Pass, as `runner` in `~/contests`: `podman info --format json` shows `"rootless": true`, `"cgroupVersion": "v2"` and `cpu`, `memory` and `pids` in `cgroupControllers`; `ls /sys/fs/cgroup/user.slice/user-$(id -u).slice/user@$(id -u).service/memory.peak` exists; the probe suite passes on this machine against that image:

```sh
SA_TEST_TRUSTED_IMAGE=sha256:<id> ~/sa-venv/bin/python -m unittest tests.test_sealed_run -v
podman image prune -f
```

Every test must say `ok`; a `skipped` test is a failure here. Record the figures of task 2.4.

Check the six probes (network, writes, reads, processes, CPU and memory), effective CPU/memory/swap/task limits, concurrent result/log caps, `memory.peak`, `cpu.stat`, sampled `pids.current`, and removal by run label. The fixture must also load both OCI archives, rebuild the entry image with the same id and print `equal` on replay. A host without rootless Podman does not verify these controls. The test helper uses `SA_TEST_TRUSTED_IMAGE`; without it, it tries an offline build from `sealed/Containerfile`.

Record the drive's UUID once, as `operator` with the drive mounted. Every run and replay reads it from this file, so nobody types it again:

```sh
udisksctl mount -b /dev/disk/by-label/PRIVATE
findmnt -n -o UUID /run/media/operator/PRIVATE > /srv/sa/drive-uuid
cat /srv/sa/drive-uuid
```

Pass: one UUID, not all zeros. Then, with the drive still mounted, as `runner` in `~/contests`:

```sh
~/sa-venv/bin/python scorer/replay.py run /srv/sa/replay /srv/sa/replay-results --private-uuid "$(cat /srv/sa/drive-uuid)"
```

Pass: it prints `refused: private_mounted`, which proves the file names the mounted drive. The launcher, `sealed/run.py`, uses the same check. Unmount and unplug the drive (as `operator`, `udisksctl unmount -b /dev/disk/by-label/PRIVATE`); the same `runner` command then prints `refused: inputs` (nothing is staged yet).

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

## Calibration (task 8.2)

Once, after steps 1 to 6 pass and before the first draw. This is the only calibration that freezes limits (design D-14, Answer 3). It runs the reviewed incumbent on the five practice days through `sealed/run.py` with the trusted image, one day per run.

It needs the guest network of step 3. It fetches the 250 practice frames listed in `kits/solar-m061/practice.jsonl`, 39,228,931 bytes, from the public SOHO archive at `soho.nascom.nasa.gov`. The archive needs no account and charges nothing. A rerun reads the frames from `~/.cache/sa-practice`. Nothing else is downloaded: the trusted image of step 4 is used as built. Close everything else first, because the memory rule reads `MemAvailable` just before the first day.

As `runner` in `~/contests`, with the private drive unplugged:

```sh
~/sa-venv/bin/python scorer/calibrate.py --trusted-image sha256:<id>
podman ps -a -q
podman image prune -f
```

It takes about 15 to 25 minutes [estimated]. The first run spends about 8 minutes fetching, then runs five days of 50 frames each.

Pass: it prints `PASS: freeze these limits in kits/solar-m061/kit.json`, then the limits as JSON, then the path of its record in `/srv/sa/calibration/`; `podman ps -a -q` prints nothing. The record holds, per day, wall seconds, CPU seconds, peak memory, peak tasks, result bytes, log bytes and the SHA-256 of the candidates (`candidates_sha256`), which task 8.2.1 compares with the second operator's. It also holds `MemTotal`, `MemAvailable`, swap and `numpy.show_runtime()` from the trusted image.

How the limits are derived:

- `memory`: the smallest of twice the incumbent's peak, 3 GiB, and `MemAvailable` less 1.5 GiB.
- `tasks`, `result_bytes` and `log_bytes`: twice the incumbent's maximum, never above the provisional value.
- `cpus` (1.0), `wall_seconds` (300), `scratch_bytes` and `entry_bytes` keep their provisional values.

It prints `STOP:` and a reason, and freezes nothing, when any of these holds:

- a day does not end `ran`;
- a figure is missing;
- the peak memory plus 1.5 GiB exceeds `MemAvailable`;
- the slowest day's seconds per frame, times 110 frames, exceed 200 s.

On STOP Fred decides. The record holds every figure measured.

Freeze, on PASS: one pull request that changes only these files:

- the `limits` of `kits/solar-m061/kit.json`, set to the printed values;
- the limits sentence of `kits/solar-m061/RULES.md`, which quotes them and calls them provisional;
- `MANIFEST`, regenerated with `python scorer/prepare.py manifest kits/solar-m061`.

Its description records the new `kit.sha256` (the value that command prints) and the per-day figures. Merge it before the draw. Bring the merged commit to both clones by a new bundle, as in step 4, with `git fetch /srv/sa/contests.bundle` and `git checkout <named commit>`. The trusted image stays as built.

Record of the freeze (2026-12-05, scorer commit 689b077, record `cal20261205T175430Z`): PASS, five days of 50 frames, all `ran`; slowest day 77.0 s, peak memory 745,029,632 bytes, result 1,389 bytes, log 261 bytes, 2 tasks. Frozen: `tasks` 4 and `log_bytes` 522 as printed; `cpus`, `wall_seconds`, `scratch_bytes` and `entry_bytes` unchanged. Two printed values were overruled by Fred (P293). `result_bytes` stays at 1 MiB, not 2,778 bytes: the incumbent can exceed that on a planted day of 110 frames. `memory` stays at 3 GiB, not 1,490,059,264 bytes: 745 MB at 50 frames projects linearly to about 1.64 GB at 110 frames, above twice the peak; 3 GiB is under `MemAvailable` (5,165,191,168 bytes) less 1.5 GiB. New `kit.sha256`: `e304619fe08e9758166978663bc21ad56879e053a465419a8fd63261f2113906`. PR 7 then changed `RULES.md` (what the log cap counts), not the limits; current `kit.sha256`: `4724985ed78ea178b7f6bb8bb606df99f7fc0301cb3f4d0397f05d5b22b1e89a`.

## 7. Prepare, run, score

Use a commit whose `kit.json` limits are final: a refreeze (task 8.2) is merged first. Choose a set name and a run name once; the examples use `set-01` and `run-01`.

Prepare, as `operator` in `~/contests`, with the drive mounted. For the incumbent, the entry and its review are in the clone; another entry arrives on the USB stick as `entry/detect.py` and `entry/review.json`, copied the same way.

```sh
SET=set-01
D=/run/media/operator/PRIVATE/$SET
mkdir /srv/sa/entry
cp kits/solar-m061/incumbent/detect.py kits/solar-m061/incumbent/review.json /srv/sa/entry/
~/sa-venv/bin/python scorer/prepare.py freeze --kit kits/solar-m061 --entry /srv/sa/entry/detect.py --review /srv/sa/entry/review.json --trusted-image sha256:<id> --private $D
~/sa-venv/bin/python scorer/prepare.py draw --kit kits/solar-m061 --private $D --runner /srv/sa/set --units 20 --planted <K> --plants <MIN> <MAX>
cp /srv/sa/trusted.oci $D/trusted.oci
udisksctl unmount -b /dev/disk/by-label/PRIVATE
```

`K`, `MIN` and `MAX` are your private choice at each draw: at most half the units planted. They are recorded only in the key. The draw fetches about 300 MB, about 70 minutes, and prints `set.sha256`. Unplug the drive.

Pass: `findmnt -S UUID=$(cat /srv/sa/drive-uuid)` prints nothing.

Run, as `runner` in `~/contests`:

```sh
RUN=run-01
install -d -m 2750 /srv/sa/results/$RUN
~/sa-venv/bin/python sealed/run.py --entry /srv/sa/entry/detect.py --review /srv/sa/entry/review.json --set /srv/sa/set --kit kits/solar-m061 --private-uuid "$(cat /srv/sa/drive-uuid)" --run-id $RUN --trusted-image sha256:<id> --results /srv/sa/results/$RUN --out /srv/sa/results/$RUN/record.json
grep '"status"' /srv/sa/results/$RUN/record.json
podman ps -a -q
podman save --format oci-archive -o /srv/sa/entry.oci "$(~/sa-venv/bin/python -c 'import json, sys; print(json.load(open(sys.argv[1]))["image"]["entry"])' /srv/sa/results/$RUN/record.json)"
```

Pass: `grep` prints `"status": "ran",` (any other status is the entry's result: score it all the same); `podman ps -a -q` prints nothing.

Plug the drive in, then score and save the replay inputs, as `operator` in `~/contests`:

```sh
SET=set-01
RUN=run-01
D=/run/media/operator/PRIVATE/$SET
udisksctl mount -b /dev/disk/by-label/PRIVATE
~/sa-venv/bin/python scorer/score.py --record /srv/sa/results/$RUN/record.json --key $D/key.json --candidates /srv/sa/results/$RUN --kit kits/solar-m061 --out $D/record.json
cp /srv/sa/entry.oci $D/entry.oci
mkdir $D/candidates
cp /srv/sa/results/$RUN/u*.json $D/candidates/
ls $D
```

Pass: `ls` shows `candidates`, `date-map.json`, `entries`, `entry.oci`, `freeze.json`, `horizons`, `key.json`, `originals`, `record.json`, `reviews`, `seed`, `set.json`, `trusted.oci` and `units`. Replay reads only these.

## 8. Clean up, then replay

Clean up, as `runner`, then as `operator`:

```sh
RUN=run-01
podman rm -f --filter label=stillalone.run=$RUN
podman image prune -f
rm -rf /srv/sa/results/$RUN /srv/sa/entry.oci
```

```sh
rm -rf /srv/sa/set /srv/sa/entry
```

Pass: as `runner`, `podman ps -a -q` prints nothing and `podman images` lists only `stillalone-trusted` and its base image; `ls /srv/sa` shows `contests.bundle`, `drive-uuid`, `results` (empty) and `trusted.oci`.

Replay in two steps (decision 385b). The entry runs again only as `runner`, with the drive unplugged, on copies of the non-secret files; the drive returns only to score and compare.

Stage the copies, as `operator` in `~/contests`, drive mounted. `stage` copies `units/`, `freeze.json`, `set.json`, the entry, its review and both image archives, never the key, seed, originals or record:

```sh
SET=set-01
D=/run/media/operator/PRIVATE/$SET
~/sa-venv/bin/python scorer/replay.py stage $D/record.json $D /srv/sa/replay
udisksctl unmount -b /dev/disk/by-label/PRIVATE
```

Pass: `stage` prints `staged`. Unplug the drive; `findmnt -S UUID=$(cat /srv/sa/drive-uuid)` prints nothing.

Re-run the entry, as `runner` in `~/contests`:

```sh
install -d -m 2750 /srv/sa/replay-results
~/sa-venv/bin/python scorer/replay.py run /srv/sa/replay /srv/sa/replay-results --private-uuid "$(cat /srv/sa/drive-uuid)"
podman ps -a -q
```

Pass: `run` prints `ran: ` and a status; `podman ps -a -q` prints nothing. `run` refuses with `refused: private_mounted` while the drive is mounted or any container is left, and with `refused: results` when the results folder is not empty, before it loads an image.

Plug the drive in, then score and compare, as `operator` in `~/contests`:

```sh
SET=set-01
D=/run/media/operator/PRIVATE/$SET
udisksctl mount -b /dev/disk/by-label/PRIVATE
~/sa-venv/bin/python scorer/replay.py score $D/record.json $D /srv/sa/replay-results --out $D/replay.json
```

Pass: `score` prints `equal` and writes `$D/replay.json`, the agreed outcome bound to the record's digest that `tools/rounds.py project --replay` reads (nothing is written otherwise). It runs no container: it checks the clean clone at `scorer_commit`, `kit.sha256`, the entry and review digests, `set.sha256`, the key against `set.json` and both image archives' ids against the record, then re-scores the stored output and compares all fields except `measured` and `run_at`. Entry image builds fix their creation timestamp and copied source metadata to zero so the rebuilt image id can be compared.

Clean the replay up, as `runner`, then as `operator`, then unmount and unplug the drive:

```sh
podman image prune -f
rm -rf /srv/sa/replay-results
```

```sh
rm -rf /srv/sa/replay
udisksctl unmount -b /dev/disk/by-label/PRIVATE
```

## 9. Independent replay

A second operator Fred authorises replays the record offline from the named commit and a copy of the drive, on their own x86-64 Linux machine with rootless Podman, after the code-path check of design D-14. They set up two accounts and `/srv/sa` as in steps 1 and 4 and run the three replay steps of step 8 in the same order, with their copy of the drive unplugged during `run`. Pass: `score` prints `equal`. This, not Fred's own replay, is the reproduction row 32 waits for.

## Records

The full staging records (results, measurements, probe outputs) stay on the drive. This runbook receives only the public subset of design D-13 and the pass or fail of each step, by pull request.

| Run | Date | Kit SHA-256 | Scorer commit | Set SHA-256 | Steps passed | Replay | Independent replay |
| --- | --- | --- | --- | --- | --- | --- | --- |
