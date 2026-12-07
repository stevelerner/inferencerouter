# navigator — rebuild & tuning guide

Home server `navigator`: Ollama for coding (used from Zed), on the LAN, shut down by hand at night.
This is the record of how it is set up and why, so it can be rebuilt if the boot drive dies.

- **Last verified against the live machine:** 2026-11-12
- **Scope:** the machine and Ollama. ComfyUI is deliberately not covered.
- **Contains no secrets.** Passphrases, passwords, SSH keys and the Samba password are NOT recorded
  (see [What is not captured](#12-what-is-not-captured)).
- **Contains LAN details** (IP, subnet, open ports, account names). Check the visibility of any git
  remote before pushing this file.

Where a statement is my inference rather than something I read off the machine, it says so.

Related notes on this machine (same disk, so lost with it): `~/nvidia-driver-config.md` (driver restore
procedure, written against the older pinned build 580.159.03) and `~/ComfyTools/gpu-driver-note.md`.

---

## 0. Rebuild order (checklist)

1. BIOS: Secure Boot **on (required, keep it on)**, memory at stock 5600 MT/s (no XMP profile exists). Note other BIOS settings in §12.
2. Install Ubuntu 24.04 with encrypted LVM, HWE kernel 6.17 → [§2](#2-os-and-disks)
3. Add `discard` to the LUKS line, rebuild initramfs → [§7](#7-storage-and-memory-tuning)
4. Install NVIDIA **580-open** + enroll the Secure Boot key (needs a keyboard and monitor on first reboot) → [§3](#3-secure-boot-and-the-nvidia-driver)
5. Hold the driver and kernel packages → [§3.3](#33-hold-the-driver-and-kernel)
6. Install Ollama, drop in the override, pull the models → [§4](#4-ollama)
7. Create the stability services (power limit, RAPL, LED) → [§5](#5-stability-and-power-services-we-added)
8. Firewall, SSH, xrdp, Samba → [§6](#6-network-and-remote-access)
9. Install `smartmontools`, set swappiness → [§7](#7-storage-and-memory-tuning)
10. Run the verification list → [§10](#10-verification-after-a-rebuild)

---

## 1. Hardware

| Part | Detail |
|---|---|
| CPU | Intel Core Ultra 5 245K (14 cores / 14 threads, max 5.2 GHz) |
| Board | Gigabyte B860I AORUS PRO ICE (mini-ITX) |
| RAM | 2 × 32 GB DDR5, Micron `CP32G56C46U5`, running at its rated 5600 MT/s, no ECC |
| GPU | NVIDIA GeForce RTX 5090, 32 GB, default and max power limit 600 W |
| Boot/data drive | Samsung 980 PRO 2 TB NVMe, firmware `5B2QGXA7` |
| Backup drive | Second Samsung 980 PRO 2 TB, in a USB-NVMe (Realtek) enclosure, appears as `/dev/sda` |
| NIC | Realtek RTL8125 2.5 GbE, interface `enp130s0` (negotiating 1 Gb/s at last check) |

Keep the 980 PRO firmware at `5B2QGXA7` or newer. Earlier firmware had a known wear bug.

Idle baselines (2026-11-12): GPU ≈ 15 W / 45 °C in P8, CPU ≈ 56 °C, NVMe ≈ 40 °C.

## 2. OS and disks

- Ubuntu 24.04.5 LTS, hostname `navigator`, time zone `America/New_York`.
- Kernel: HWE `6.17.0-22-generic`, pinned (see §3.3).
- Boots to `multi-user.target`. There is no local GUI; the desktop is only reached through xrdp (§6).
- NIC is managed by NetworkManager with DHCP. At last check the address was `192.168.68.71/22` and the router `192.168.68.1`.
  Make a DHCP reservation on the router so the address does not change.

Disk layout of the main drive (standard Ubuntu "encrypted LVM" install):

| Partition | Size | Use |
|---|---|---|
| `nvme0n1p1` | 1 GB | EFI, vfat, `/boot/efi` |
| `nvme0n1p2` | 2 GB | `/boot`, ext4 |
| `nvme0n1p3` | rest | LUKS → LVM `ubuntu-vg/ubuntu-lv`, ext4, `/` |

- Swap is an 8 GB file, `/swap.img`.
- **The LUKS passphrase is typed at every boot** (`/etc/crypttab` uses `none`). The box cannot boot
  unattended, so someone must be at the keyboard (or have remote console access) after every power-on.
- The backup drive has a LUKS partition (`/dev/sda1`) that is **not** in `crypttab`. It is unlocked by hand:
  `sudo cryptsetup open /dev/sda1 backup`, then it mounts at `/mnt/backup` (ext4, `nofail`, by UUID in `/etc/fstab`).

## 3. Secure Boot and the NVIDIA driver

### 3.1 Why 580-open

- The RTX 5090 (Blackwell) is only supported by the **open** NVIDIA kernel modules, so the `-open` flavour is required.
- The 580 branch is the known-stable one on this machine. A jump to a newer branch broke things once
  before, so the branch is deliberately frozen.
- Installed: `580.178.04-0ubuntu0.24.04.1` from the Ubuntu archive (not NVIDIA's `.run` installer).

### 3.2 Install

```bash
sudo apt install nvidia-dkms-580-open nvidia-kernel-source-580-open nvidia-kernel-common-580 \
                 nvidia-utils-580 libnvidia-compute-580
# If the exact 580.178.04 build is no longer in the archive, any 580.x-open build is fine.
# Do NOT install the 590/595 branches.
```

These are the driver packages actually installed. I did not check whether the `nvidia-driver-580-open`
metapackage would pull in extras. It is not what is installed today.

Settings that come with the package or GRUB:

- `/etc/modprobe.d/nvidia-graphics-drivers-kms.conf` (written by the package):
  `nvidia_drm modeset=1`, `NVreg_PreserveVideoMemoryAllocations=1`, `NVreg_TemporaryFilePath=/var`
- `/etc/default/grub`: `GRUB_CMDLINE_LINUX_DEFAULT="nvidia-drm.modeset=1"` (run `sudo update-grub` after editing)

### 3.3 Hold the driver and kernel

This is the main stabiliser: `apt upgrade` can never move the driver or kernel.

```bash
# Minimum set, what must stay frozen:
sudo apt-mark hold nvidia-dkms-580-open nvidia-kernel-source-580-open nvidia-kernel-common-580 \
     nvidia-utils-580 libnvidia-compute-580 nvidia-settings nvidia-prime \
     nvidia-container-toolkit nvidia-container-toolkit-base nvidia-docker2 \
     linux-image-generic linux-headers-generic

sudo apt-mark hold nvidia-firmware-580-580.178.04

# The live machine holds ~420 packages. Per ~/nvidia-driver-config.md, most are the OTHER driver branches
# (460 ... 595), held by Ubuntu's driver-switching tooling so a plain `apt upgrade` cannot pull in a
# different branch. I did not verify that origin. Optional equivalent if you want the same effect:
apt-cache pkgnames | grep -E '^(lib)?nvidia-' | xargs sudo apt-mark hold
```

Rules for updating afterwards:

- Use `sudo apt upgrade`, **never** `dist-upgrade`, `full-upgrade` or a blind `autoremove`.
  On 2026-11-12 a simulated `dist-upgrade` was the only path that touched NVIDIA's build tooling (a `dkms` update).
- A simulated plain `apt upgrade` then changed 165 packages and none were NVIDIA, kernel or CUDA.
- The hold also blocks NVIDIA security fixes. The 580 branch gets no patches until you move it on purpose.
- Only the `-22` kernel is installed. There is no fallback kernel after the old `-20` was removed.

### 3.4 Secure Boot (important on a rebuild)

Secure Boot is **enabled**. DKMS builds the NVIDIA modules and signs them with a Machine Owner Key (MOK).

- Key files: `/var/lib/shim-signed/mok/MOK.priv` and `MOK.der`. They live on the boot drive, so after a
  drive loss a **new key is generated** and must be enrolled again.
- Enrolled keys at last check: Canonical's CA, `navigator Secure Boot Module Signature key`, and an older
  `navigationcomputer ...` key from a previous hostname.
- On reinstall: apt asks for a one-time MOK password while installing `nvidia-dkms-580-open`. Reboot, and at
  the blue "MOK management" screen choose **Enroll MOK** and enter that password. This needs a monitor and keyboard.
- Without it the module will not load and `nvidia-smi` fails. Secure Boot is required on this machine: keep it on and enroll the key; do not turn it off.
- Check: `modinfo -F signer nvidia` should print the `navigator Secure Boot Module Signature key`.

## 4. Ollama

### 4.1 Install

- Version at last check: **0.40.21** (upgraded 2026-12-05; §4.4 was measured on 0.32.15). Binary `/usr/local/bin/ollama`, libraries `/usr/local/lib/ollama/`.
  `qwen3.8` requires Ollama ≥ 0.32.12.
- Installed with the official script, which also creates the `ollama` user and `ollama.service`:

```bash
curl -fsSL https://ollama.com/install.sh | OLLAMA_VERSION=0.40.21 sh
```

- System user `ollama` (home `/usr/share/ollama`, shell `/bin/false`, groups `ollama`, `video`, `render`).
  `sl` is in the `ollama` group.
- Model store: `/usr/share/ollama/.ollama/models` (≈ 18 GB for the models in §4.3; 53 GB on 2026-12-05 with `qwen4` still pulled). **It is not backed up anywhere**, so a rebuild means re-downloading.

### 4.2 Service

`/etc/systemd/system/ollama.service` is the stock unit from the installer:

```ini
[Unit]
Description=Ollama Service
After=network-online.target

[Service]
ExecStart=/usr/local/bin/ollama serve
User=ollama
Group=ollama
Restart=always
RestartSec=3
Environment="PATH=/home/sl/.local/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:/usr/games:/usr/local/games:/snap/bin"

[Install]
WantedBy=default.target
```

All tuning is in a drop-in, `/etc/systemd/system/ollama.service.d/override.conf`
(create with `sudo systemctl edit ollama`):

```ini
[Service]
Environment="OLLAMA_HOST=0.0.0.0"
Environment="OLLAMA_KEEP_ALIVE=60m"
Environment="OLLAMA_NUM_CTX=196608"
Environment="OLLAMA_CONTEXT_LENGTH=196608"
Environment="OLLAMA_FLASH_ATTENTION=1"
Environment="OLLAMA_KV_CACHE_TYPE=q8_0"
Environment="OLLAMA_NUM_PARALLEL=1"
Environment="OLLAMA_MAX_LOADED_MODELS=3"
```

Then `sudo systemctl daemon-reload && sudo systemctl restart ollama`.

| Setting | Why |
|---|---|
| `OLLAMA_HOST=0.0.0.0` | Serve the whole LAN. There is no authentication, so the firewall (§6) is the only gate. |
| `OLLAMA_KEEP_ALIVE=60m` | Used for coding: avoid cold model loads between prompts. Short values free VRAM sooner. |
| `OLLAMA_CONTEXT_LENGTH=196608` | 192k context for coding agents. The model's native maximum is 262144. |
| `OLLAMA_NUM_CTX` | Same number. I do not believe current Ollama reads this variable; it looks like a harmless leftover. |
| `OLLAMA_FLASH_ATTENTION=1` | Required for the quantised KV cache and cheaper long-context attention. |
| `OLLAMA_KV_CACHE_TYPE=q8_0` | Halves KV-cache memory. Slight quality cost, not noticed in use. |
| `OLLAMA_NUM_PARALLEL=1` | Context memory scales with parallel slots. At 192k, more than 1 will not fit. |
| `OLLAMA_MAX_LOADED_MODELS=3` | Main model + embedding model + autocomplete model can stay resident. |

### 4.3 Models

| Model | Size | Notes |
|---|---|---|
| `qwen3.8:27b-mtp-q4_K_M` | 17 GB | Main coding model. 27.3B params, Q4_K_M, native 262144 context; supports completion, vision, tools, thinking. |
| `nomic-embed-text:latest` | 274 MB | Embeddings. |
| `qwen2.5-coder:1.5b-base` | 986 MB | Small base model. My inference: used for fast tab-autocomplete. |

```bash
ollama pull qwen3.8:27b-mtp-q4_K_M
ollama pull nomic-embed-text
ollama pull qwen2.5-coder:1.5b-base
```

I could not confirm from the machine that these tags are still downloadable. If one is gone, pick the closest tag.

`qwen4:35b-a3b-q4_K_M` was tried and not adopted ([results](../harnesses/evidence/qwen4-vs-qwen3.8-results.md)); a rebuild
does not need it.

The Zed side (rules file, settings fragment) is in [`../harnesses/zed/`](../harnesses/zed/README.md).

### 4.4 Measured effect of the tuning (2026-11-12)

Test: `qwen3.8:27b-mtp-q4_K_M` at 196608 context, a unique 5.3k-token prompt per run (so the prompt cache
could not inflate results), 116 generated tokens, three runs each.

| Setup | Prefill | Decode | Placement | Peak GPU power |
|---|---|---|---|---|
| 600 W, no flash attention, f16 KV | ≈ 2220 tok/s | ≈ 60 tok/s | 92% GPU / 8% CPU | 482 W |
| 475 W, otherwise unchanged | ≈ 2155 tok/s | ≈ 60 tok/s | 92% GPU / 8% CPU | 421 W |
| 475 W + flash attention + q8 KV | ≈ 2840 tok/s | ≈ 140 tok/s | 100% GPU | not measured |

The root cause was the 192k KV cache overflowing 32 GB of VRAM and pushing part of the model onto the CPU.
Flash attention plus the q8 cache fixed it (≈ 27 GB used, ≈ 5.6 GB free). The 475 W limit cost ≈ 3% prefill
and nothing on decode.

## 5. Stability and power services we added

All are in `/etc/systemd/system/`. After creating any: `sudo systemctl daemon-reload && sudo systemctl enable --now <name>`.

| Unit | Purpose | State at last check |
|---|---|---|
| `nvidia-power-limit.service` | Cap the GPU at 475 W, enable persistence mode | active, works |
| `rapl-fix.service` | Force the CPU long-term power limit to 125 W | active, works |
| `gpu-led-off.service` | Turn off the RTX 5090 RGB LEDs | runs OK; effect on the LEDs unverified |
| `nvidia-shutdown.service` | Unload NVIDIA modules cleanly at shutdown | repaired 2026-11-12, active; confirmed at a real shutdown (§5.4) |
| `smartmontools.service` | SMART monitoring of both SSDs | active (installed 2026-11-12) |

### 5.1 `nvidia-power-limit.service`

```ini
[Unit]
Description=Set NVIDIA GPU power limit to 475W
After=multi-user.target systemd-modules-load.service
Wants=systemd-modules-load.service

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/bin/nvidia-smi -pm 1
ExecStart=/usr/bin/nvidia-smi -pl 475

[Install]
WantedBy=multi-user.target
```

Why: a mini-ITX build with a 600 W card. Measured peak under Ollama load was only ≈ 480 W, so 475 W costs about 3% of
prefill and nothing on decode, while lowering heat and strain on the power connector. The limit resets on reboot, hence the unit.

### 5.2 `rapl-fix.service`

```ini
[Unit]
Description=Fix RAPL power limit
After=multi-user.target

[Service]
Type=oneshot
ExecStart=/bin/bash -c 'for i in $(seq 1 30); do echo 125000000 > /sys/class/powercap/intel-rapl/intel-rapl:0/constraint_0_power_limit_uw && val=$(cat /sys/class/powercap/intel-rapl/intel-rapl:0/constraint_0_power_limit_uw) && [ "$val" = "125000000" ] && exit 0; sleep 2; done; exit 1'
RemainAfterExit=yes

[Install]
WantedBy=multi-user.target
```

Sets the CPU's sustained limit (PL1) to 125 W, Intel's stock value for the 245K. The write is retried for up to 60 s and
verified. My inference is that firmware or the BIOS leaves a different value at boot and the retry loop wins the race.
Current values: long-term 125 W, short-term 159 W.

### 5.3 `gpu-led-off.service`

```ini
[Unit]
Description=Turn off RTX 5090 RGB LEDs
After=multi-user.target

[Service]
Type=oneshot
ExecStart=/opt/openrgb/openrgb --device 0 --mode static --color 000000

[Install]
WantedBy=multi-user.target
```

Needs OpenRGB (`0.9+ git2378`, a standalone binary at `/opt/openrgb/openrgb`, not from apt). Its log warns
"OpenRGB udev rules are not installed", so I could not confirm the LEDs actually go dark. If they do not,
install the OpenRGB udev rules.

### 5.4 `nvidia-shutdown.service` — repaired 2026-11-12

Purpose: unload the NVIDIA kernel modules just before power-off. The unit dates from 2026-03-28; the original
reason is not recorded (my guess: helping the 5090 power down and re-initialise cleanly).

It had three independent faults, so it had never actually run (zero journal entries, and
`systemd-analyze` said `Unit gdm.service not found`):

1. `Requires=gdm.service`: GDM is not installed (the box uses LightDM; `gdm3` is masked), so it could not start.
2. `After=` the GPU users: stop order is the reverse of start order, so it would have stopped *before* them,
   while the GPU was still busy.
3. `DefaultDependencies=no` without `Conflicts=shutdown.target`: nothing guaranteed it was stopped at shutdown.

Current unit:

```ini
[Unit]
Description=Unload NVIDIA kernel modules cleanly at shutdown
DefaultDependencies=no
Before=ollama.service docker.service containerd.service comfyui.service xrdp.service xrdp-sesman.service
# The xrdp session's Xorg holds the NVIDIA DRM device; stopping AFTER user.slice means the session has ended.
Before=user.slice
Before=shutdown.target reboot.target halt.target
Conflicts=shutdown.target

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/bin/true
# "-" = a failed unload (module still in use) is logged but never fails the unit or blocks shutdown.
ExecStop=-/sbin/modprobe -r nvidia_uvm nvidia_drm nvidia_modeset nvidia
# Hard bound: if the unload ever hangs, systemd kills it and shutdown continues.
TimeoutStopSec=30

[Install]
WantedBy=multi-user.target
```

(`comfyui.service` appears only so the unit is ordered correctly if that service is ever running; it is harmless otherwise.)

What I know and what I do not:

- The four shutdowns before the fix (2026-09-27, 09-28, 11-02, 11-09) were all clean, with no NVRM/Xid errors,
  even though this unit never ran. There was no observed shutdown problem for it to solve.
- Live test with the GPU idle: the `ExecStop` ran in 0.1 s, did not hang, and unloaded `nvidia_uvm`.
  `nvidia_drm` refused ("in use") because the xrdp session's Xorg holds the NVIDIA render node
  (`/dev/dri/renderD128`); that is why the unit is ordered after `user.slice`.
- `systemd-analyze verify` is clean and no ordering cycles were found.
- **Confirmed at a real shutdown (2026-11-12):** the unit stopped cleanly in about 1 s with no `modprobe: FATAL`
  line, the machine rebooted with a working GPU, and the SSD unsafe-shutdown counter did not rise (see §7).
  Check any time with `journalctl -b -1 -u nvidia-shutdown`: "Stopped" is success; a
  `Module ... is in use` line means something still held the GPU and is harmless.
- Rollback: `sudo systemctl disable --now nvidia-shutdown.service` (the old unit was inert, so this restores prior behaviour).

**Gotcha: never unload `nvidia_uvm` on a running system.** It does not reload on demand here. Ollama then
silently falls back to CPU (about 7 tok/s and 0 MiB of VRAM in use). Recovery:
`sudo modprobe nvidia_uvm && sudo systemctl restart ollama`. At boot the module is loaded normally.

### 5.5 Other tuning

- **Power profile:** `power-profiles-daemon`, `balanced` (energy preference `balance_performance`; governor `powersave`
  with `intel_pstate` active is the normal pairing). Left as is.
- **GPU persistence mode:** enabled by `nvidia-power-limit.service`.
- **`sysstat`** collection timers are enabled (Ubuntu default).

## 6. Network and remote access

The box is meant to be reachable on the LAN. Everything is scoped to the LAN subnet **`192.168.68.0/22`**.

### 6.1 Firewall (`ufw`, default deny incoming)

```bash
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow from 192.168.68.0/22 to any port 22    proto tcp     # ssh
sudo ufw allow from 192.168.68.0/22 to any port 11434 proto tcp     # ollama
sudo ufw allow from 192.168.68.0/22 to any port 3389  proto tcp     # xrdp
sudo ufw allow from 192.168.68.0/22 to any app Samba                # smb
sudo ufw enable
```

No rule allows traffic from "Anywhere". On 2026-11-12 Ollama, xrdp and Samba (previously allowed from any
source) were restricted to the LAN, and the Vast.ai-era rules `8888/tcp` and `16384:16483` (tcp and udp) were
deleted. Other LAN-scoped app ports (8000, 8188) belong to other projects. Stale rules for the old
`192.168.1.0/24` subnet remain (see §11).

Docker note: a container with a published port bypasses `ufw`. No containers run today, but remember this if you start one.

### 6.2 SSH

Socket-activated `ssh.socket` on port 22; `sl` has `~/.ssh/authorized_keys`. `/etc/ssh/sshd_config.d/` is empty, so
the Ubuntu defaults apply. I could not read the effective config (sshd refused `-T` under socket activation), so
check `PasswordAuthentication` yourself and consider key-only login.

### 6.3 xrdp desktop

The only graphical session. Packages: `xrdp`, Cinnamon. Port 3389, `security_layer=negotiate`, `crypt_level=high` (defaults).
Custom pieces in `/home/sl`:

`~/.xsession`:

```sh
xsetroot -solid '#3c3c3c'
export XDG_SESSION_TYPE=x11
export XDG_CURRENT_DESKTOP=X-Cinnamon
# export LIBGL_ALWAYS_SOFTWARE=1   # disabled 2026-08-03: mesa 25.2.8-...24.04.2 llvmpipe stalls muffin paint loop under xrdp
# export GALLIUM_DRIVER=llvmpipe
export DCONF_PROFILE=sl
exec dbus-launch --exit-with-session cinnamon-session --session=cinnamon-rdp
```

`~/.xsessionrc`: `export GNOME_KEYRING_CONTROL=/run/user/1000/keyring`

`/usr/share/cinnamon-session/sessions/cinnamon-rdp.session`:

```ini
[Cinnamon Session]
Name=Cinnamon RDP
RequiredComponents=cinnamon;org.cinnamon.ScreenSaver;cinnamon-killer-daemon;
DesktopName=X-Cinnamon
```

**Graphics: the xrdp X server must use the Intel iGPU, not the RTX 5090.** `/etc/X11/xrdp/xorg.conf` has

```
Section "Device"
    Identifier "Video Card (xrdpdev)"
    Driver "xrdpdev"
    Option "DRMDevice" "/dev/dri/by-path/pci-0000:00:02.0-render"
    Option "DRI3" "1"
EndSection
```

`pci-0000:00:02.0` is the Intel iGPU (Arrow Lake). The file used to say `/dev/dri/renderD128`, which just means
"whichever GPU the kernel numbers first", and that order is not stable between boots. On 2026-11-12 (before a
reboot) `renderD128` was the NVIDIA card; with no NVIDIA GL/Vulkan userspace libraries installed, glamor failed and
the whole session fell back to software rendering (Mesa `llvmpipe`), so Zed ran at about 190% CPU. After the reboot
the numbers flipped, the Intel iGPU became `renderD128`, and Zed dropped to a few percent. The by-path name removes the dependency.
Check after login: `glxinfo -B | grep renderer` should say `Mesa Intel(R) Graphics (ARL)`, not `llvmpipe`.
The NVIDIA card is deliberately not used for the desktop (it would need `libnvidia-gl-580`, held with the driver set).
A `dconf` profile named `sl` is referenced; its contents are not captured here.

### 6.4 Samba

One share, defined in `/etc/samba/smb.conf`:

```ini
[shared]
   path = /home/sl/
   read only = No
   valid users = sl
```

That shares the whole home directory read-write. Set the Samba password with `sudo smbpasswd -a sl`.

## 7. Storage and memory tuning

| Change | How | Why |
|---|---|---|
| TRIM through LUKS | `/etc/crypttab`: `dm_crypt-0 UUID=<luks-uuid> none luks,discard`, then `sudo update-initramfs -u` | Without `discard`, `fstrim` could not reach the root filesystem (it only trimmed `/boot`). Trade-off: free-block patterns become visible to someone holding the raw disk. |
| Weekly trim | `fstrim.timer` (enabled by default) | Does the actual trimming. |
| Swappiness | `/etc/sysctl.d/90-swappiness.conf`: `vm.swappiness=10` | 62 GB RAM; avoid needless swap writes. |
| SMART monitoring | `sudo apt install smartmontools` (service is `smartmontools`; `smartd` is only an alias) | Watches both SSDs. Alerts go to the system log only; no mail is configured. |

TRIM through LUKS is confirmed: after the reboot, `sudo fstrim -v /` trimmed 1.3 TiB (2026-11-12). Later runs take seconds.

SMART baseline (2026-11-12), both drives: health PASSED, Percentage Used 0%, Available Spare 100%, no media errors.

| Drive | Unsafe shutdowns | Power cycles |
|---|---|---|
| Main NVMe | 234 | 334 |
| Backup (USB) | 634 | 1,972 |

The unsafe-shutdown count is high for the main drive. If it keeps rising after clean shutdowns, something is cutting
power before the drive is told. See §5.4. Recheck with `sudo smartctl -a /dev/nvme0n1`.

## 8. Docker

- Docker `29.8.1` (+ Compose `5.5.1`) from Docker's own apt repo (`download.docker.com/linux/ubuntu noble`).
- NVIDIA container support: `nvidia-container-toolkit` `1.17.8` and `nvidia-docker2` `2.13.0`, both held (§3.3).
- Not used for Ollama, which runs natively. Docker once held an Open WebUI + SearXNG setup that is not running.
- State today: no images, no containers, one volume `open-webui` (1.1 GB, contains `webui.db`, i.e. chat history),
  kept on purpose. Docker's data now lives on the normal root filesystem (`/var/lib/docker`).
- `/etc/docker/daemon.json` is now just `{"exec-opts": ["native.cgroupdriver=cgroupfs"]}`. I kept the `cgroupfs`
  driver because it is not Vast.ai-specific; its origin is not recorded.
- **No `nvidia` runtime is registered.** The old one pointed at a deleted Vast.ai shim. If GPU containers are
  needed: `sudo nvidia-ctk runtime configure --runtime=docker && sudo systemctl restart docker`.
- Until 2026-11-12 Docker's root was a 548 GB XFS loop file (`/var/lib/docker-loop.xfs`, mounted with `pquota`).
  It was created 8 minutes after the Vast.ai installer began, so it was Vast.ai infrastructure. It and its
  `/etc/fstab` line are gone. Do not recreate it.
- Docker bypasses `ufw` for published container ports. No containers run today.

## 9. Backups

- `/mnt/backup` holds a mirror made by `~/ComfyTools/sync-comfy.sh`. It covers ComfyUI-related files only and was last run 2026-09-20.
- **Not backed up anywhere:** the Ollama models, `/etc`, `/home/sl`, the Docker `open-webui` volume.
- Ollama models are re-downloadable, so copying them is optional (it saves ≈ 18 GB of download).
- This file lives in the `ai` git repo, off the box. Keep it pushed.

## 10. Verification after a rebuild

| Check | Command | Expected |
|---|---|---|
| Driver loaded, signed | `nvidia-smi` and `modinfo -F signer nvidia` | `580.x`, RTX 5090; signer is the `navigator ...` key |
| Power limit | `nvidia-smi -q -d POWER \| grep 'Requested Power Limit'` | 475.00 W |
| CPU limit | `cat /sys/class/powercap/intel-rapl/intel-rapl:0/constraint_0_power_limit_uw` | 125000000 |
| Holds | `apt-mark showhold \| grep -c .` | non-zero; includes `nvidia-dkms-580-open`, `linux-image-generic` |
| Upgrade is safe | `apt-get -s upgrade \| grep -iE 'nvidia\|linux-image'` | no output |
| Ollama up | `curl -s localhost:11434/api/tags` | JSON listing the three models |
| Ollama placement | run a prompt, then `ollama ps` | `100% GPU`, context `196608` |
| VRAM | `nvidia-smi --query-gpu=memory.used --format=csv` | ≈ 27 GB with the main model loaded |
| Decode speed | a ~100-token generation | ≈ 140 tok/s (60 means flash attention / KV settings are missing) |
| Firewall | `sudo ufw status` | only `192.168.68.0/22` sources for 22, 11434, 3389, Samba |
| TRIM | `sudo fstrim -v /` | several GiB trimmed |
| Swappiness | `sysctl vm.swappiness` | 10 |
| SMART | `sudo smartctl -H /dev/nvme0n1` | PASSED |
| Failed units | `systemctl --failed` | none |

## 11. Known leftovers and gotchas

**Vast.ai has been removed (second pass, 2026-11-12).** The first removal on 2026-08-02 missed these, and all are
now gone: root's crontab (8 jobs that fetched and ran scripts as root) and an orphaned `vastai_kaalia` crontab;
the passwordless-sudo entry for the deleted `vastai_kaalia` user and its `limits.conf` line;
`/etc/apt/preferences.d/vast-packages` (version pins); `/usr/local/bin/vastai-run-update`; `/root/vast`;
`~/.config/vastai/vast_api_key`; the Vast.ai registry mirrors and dead runtime in Docker's `daemon.json`;
the Docker XFS loop file (§8) with about 3.8 GB of `read_test`/`write_test` benchmark files; the `libvirt-dev`,
`libvirt0` and `libvirt-l10n` packages; the firewall rules for ports `8888` and `16384:16483`; and
`/etc/sysctl.d/99-vastai-conntrack.conf`.

Still to do outside this machine: **revoke the Vast.ai API key** in your Vast.ai account and delist the machine.
Harmless remnants: `/etc/passwd-` and `/etc/shadow-` (system backup copies) still mention the deleted
`vastai_kaalia` user until the next account change, and the generic `xfsprogs` package is left installed.
If Vast.ai processes, services or connections ever reappear, treat it as a regression.

Other items:

1. The account `slrdp` has full sudo (`/etc/sudoers.d/slrdp`). Left as is, by choice.
2. **Stale firewall rules:** `192.168.1.0/24` rules for 22, 3000, 8080, 11434, 3389 (an old router subnet).
3. **No fallback kernel.** Only `6.17.0-22` is installed. An orphaned `/boot/initrd.img-6.17.0-14-generic` remains.
4. `OLLAMA_NUM_CTX` in the override is probably unused (§4.2).
5. **The Secure Boot key is on the same disk** as the system. Losing the disk means re-enrolling a new key (§3.4).
6. **Never unload `nvidia_uvm` on a live system** (§5.4).

## 12. What is not captured

Save these separately, they are not in this file:

- The **LUKS passphrases** for both drives (put them in a password manager; there is no keyfile).
- Contents of `/home/sl` (Zed settings, dotfiles, `~/.ssh` keys, `~/.ollama` client config, the `sl` dconf profile, browser profiles).
- The Samba password database and the Ollama server identity key (`/usr/share/ollama/.ollama/id_ed25519`, only needed to push models to ollama.com).
- **BIOS settings.** They cannot be read from the OS. Record at least: Secure Boot on, memory at stock speed, the
  "restore on AC power loss" option, ASPM and PCIe settings, and the fan curve. Wake-on-LAN is disabled in the OS
  (`Wake-on: d`); it would need a BIOS setting plus `nmcli` to enable.
- A copy of this file outside the boot drive: push it to a git remote you control, or copy it to the backup SSD.

## 13. Change log

- **2026-12-05** — Ollama upgraded 0.32.15 to 0.40.21; the override still applies. The §10 checks were not all run.
  Tried `qwen4:35b-a3b-q4_K_M`; kept `qwen3.8` as the coding model.

- **2026-11-12 (after reboot)** — Confirmed: root TRIM works (1.3 TiB trimmed); `nvidia-shutdown.service` ran cleanly at a
  real shutdown; main-drive unsafe-shutdown counter unchanged at 234.

- **2026-11-12 (later)** — Vast.ai fully removed (§11). Docker moved off the XFS loop file; `daemon.json` cleaned (§8).
  Firewall ports `8888` and `16384:16483` deleted. `nvidia-shutdown.service` repaired (§5.4). Secure Boot recorded as required.

- **2026-11-12** — System review. Added: `nvidia-power-limit.service` (475 W), Ollama flash attention + q8 KV cache,
  LAN-only firewall for Ollama/xrdp/Samba, LUKS `discard`, `smartmontools`, swappiness 10. Removed: old kernel `6.17.0-20`,
  Docker images and empty volumes, `99-vastai-conntrack.conf`. Pending a reboot: LUKS `discard` takes effect.
