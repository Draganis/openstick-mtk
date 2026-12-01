# Laboratory notes
## 2026-11-28 to 2026-11-30 (retrospective)
- Board UFI6735W_V1.1; reported MT6735V, MT6328V, Samsung KMN9X000RM-B209. DA reports 256 MiB RAM, 1792 MiB eMMC user area, 2 MiB each boot region.
- USB preloader 0e8d:2000, BROM 0e8d:0003. Normal boot loops about every 24 s, preloader visible 2–3 s. No ADB, fastboot, USB Ethernet or Wi-Fi observed. CDC ACM AT/ATI gave no response.
- Legacy DA reads inconsistent despite matching 16-bit transfer checksums. Full 1792 MiB dump is NOT a verified backup. Individual boot/recovery/modem partitions and preloader were saved, also unverified. Kernel gzip signatures repeat at exact DA packet spacing (1 MiB or 64 KiB), decompression fails; ext4 checks fail. This suggests acquisition-path corruption but does not prove storage health.
- Eight individual 64 KiB reads forward/reverse: only 2/8 matching; disabling USB fast mode did not fix. Alternative MTK_AllInOne_DA_mt6590.bin vs MTK_DA_V5.bin: two 512 KiB reads matched 0/8 blocks. Both agents contain 0x6735 entry.
- Factory reset was performed earlier: userdata/cache formatted successfully according to DA, no improvement. No subsequent intentional persistent flash writes.
- META/Fastboot requests did not establish new interfaces. Stage1 upload succeeded but Stage2 verification returned no data. Host originally read one byte at a time and did not stop on short reads.
## 2026-12-01
- Rebuilt unmodified generic_stage1_payload.bin with ARM GCC 14.2; exact SHA256 0cec003fb8b594ed374270debc0aefb198d03d66d0f4ef3db5d5f1e706098296 (1000 bytes), matching shipped binary. Source command 0x4002 is commented out; confirmed missing feature, not evidence of bad RAM.
- Re-enabled read command and trailing ACK in separate source copy. Fixed payload 1080 bytes SHA256 1db0e54277ebada54b09cea490e48a0c855ed2e72db0e4c2dba9ce5897633ea6. Host verification now reads 64-byte chunks and aborts on mismatch or missing bytes.
- Remote port cycle on Lenovo hub 1-2.3 port 2 and its USB3 peer. Start waiting client before re-enabling ports. Kernel confirmed disconnect and new enumeration.
- Custom Stage1 loaded, Stage2 16 KiB padded image verified byte-for-byte, jump 0x201000 acknowledged. Independent stage2.py memread of 256 bytes at 0x201000 exactly matched payload. Not a complete RAM test.
- Stage2 eMMC 512 KiB read at 0x1d80000 timed out after progress showed first sector; output file zero bytes (buffered). Need fresh session and single-sector tests. No flash writes in these tests.
