# Director Dev Tools (preview)

ใช้เฉพาะ clone ของ auy7179/ComfyUI-Hand-Tie-Clips-Director. ไม่มี fetch, pull, push หรือ upstream mutation ใน Deploy tool.

1. GitHub Desktop: เลือก director-dev, Fetch origin / Pull origin.
2. เปิดโฟลเดอร์ director_devtools แล้วรัน CHECK_VERSION.cmd (dry-run).
3. ปิด ComfyUI, รัน DEPLOY_DEV.cmd, พิมพ์ DEPLOY. เป็น integration test ไม่ใช่ HF1.3 Full.
4. Restart ComfyUI / Ctrl+Shift+R. ตรวจ Standard, AI Assist, RefMod, Writer, MV.
5. หากมีบั๊ก ปิด ComfyUI และรัน ROLLBACK.cmd พิมพ์ ROLLBACK.

DEPLOY_STABLE.cmd ใช้ remote-tracking director-stable จาก fetch ล่าสุด แม้เปิดโฟลเดอร์จาก director-dev. ไม่ใช้ไฟล์ dirty จาก working tree. Python ใช้ Pixaroma Embedded; override DIRECTOR_PYTHON และ DIRECTOR_TARGET ผ่าน environment variables ถ้าตำแหน่งต่างจากค่าเริ่มต้น. ต้องมี Python 3.9+ และ Git.

การติดตั้งครั้งแรกต้องเป็น HF1.2 ที่ตรงกับ baseline 3034668. ตรวจ byte content ของไฟล์ที่จะเปลี่ยนก่อนเขียน (อนุญาต CRLF/LF สำหรับ UTF-8 เท่านั้น). Backup อัตโนมัติเก็บนอก custom_nodes ใน director_studio_backups/git-deploy; rollback ตรวจ SHA-256 ก่อนคืนไฟล์. ไม่แตะ local LLM config, legacy DIRECTOR_BUILD.json, model weights, workflow, .git, docs, devtools. Runtime allowlist มีขอบเขตจำกัด: ตรวจรายการ Excluded ทุกครั้ง. DIRECTOR_GIT_DEPLOY.json เป็นสถานะ local ใหม่; legacy manifest ไม่ได้อัปเดต จึงห้ามใช้ installer ZIP เก่าทับหลังเริ่ม Git deployment. ไม่ commit ไฟล์ local state/config. ไม่รับประกันการ recovery อัตโนมัติถ้าเครื่องดับกลางการเขียน; transaction backup ยังอยู่. ต้องปิด ComfyUI และไม่รันหลาย deployment พร้อมกัน.

ทดสอบกลไกกับสำเนา installed HF1.2 และ local Git fixture: dry-run, apply, config preservation, drift rejection, byte-identical rollback. Windows launcher, actual upstream merge deployment และ ComfyUI runtime ยังรอทดสอบ. Manual full backup/release packaging ยังไม่รวม.
