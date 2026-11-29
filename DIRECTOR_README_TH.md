# H3 Director Studio 0.1.0 — Foundation (local fork builder)

ใช้ Hand Tie Clips ที่ติดตั้งอยู่ในเครื่องเป็นฐาน ไม่ใช่ ZIP ของ upstream เต็มชุด: เครื่องจัดทำไม่สามารถดาวน์โหลดทั้ง repository ได้ จึงสร้างสำเนาและแพตช์บนเครื่อง Windows ของคุณเมื่อรันตัวติดตั้ง

## ติดตั้ง
1. Save workflow, ปิด ComfyUI และสำรอง `ComfyUI/user/sandpies_th_en` (รวมไฟล์ที่ใช้ในคลังภาพไว้ใน `input`) ก่อน
2. แตก ZIP ที่ใดก็ได้ **นอก custom_nodes**. เปิด `INSTALL.cmd`. ค่าเริ่มต้นเป็น Pixaroma ที่ `C:\Pixaroma\ComfyUI-Easy-Install\ComfyUI`.
3. โปรแกรมตรวจไฟล์และ anchor ของ Standard Writer ก่อนสร้างสำเนาใน `ComfyUI/director_studio_builds`. ถ้าไม่ตรง จะหยุด ไม่แก้ต้นฉบับ. เมื่อถาม Activate ให้ตอบ y เฉพาะเมื่อ ComfyUI ปิดแล้ว. การ activate ย้าย Hand Tie Clips และ Companion เดิมไป `director_studio_backups` นอก custom_nodes แล้วเปิดใช้ Fork (ID และ route เดิมเพื่อรองรับ workflow เดิม). ห้ามติดตั้งสองชุดพร้อมกัน.
4. เปิด ComfyUI และ Ctrl+Shift+R. เปิด HTC Workflow เดิม > Standard. เหนือ/ใต้ Brief จะมีแถบ DIRECTOR STUDIO พร้อม Visual Bank และ Check Prompt. Settings เดิมของ Companion ย้ายเข้ามาเป็นโมดูล legacy ใน Fork; ใช้ cache เดิม ไม่ได้ rewrite ทุกระบบให้ native.
5. ถ้าบั๊ก ให้ปิด ComfyUI แล้วรัน `ROLLBACK.cmd` เพื่อคืนโฟลเดอร์ต้นฉบับ. ข้อมูลใน user และ input ไม่ถูกลบ. Director ถูกเก็บไว้ใน director_studio_builds.

สำหรับเครื่องที่ใช้ path อื่น: `python build_director.py build --comfyui "D:\ComfyUI"` จากนั้น `activate` หรือ `rollback` ด้วย argument เดียวกัน. หากชื่อโฟลเดอร์ upstream ต่างจากมาตรฐาน อย่า activate จนจัดชื่อหรือย้ายสำเนาที่ชนกันออกก่อน. ใช้ `--source` สำหรับ build จากสำเนา source ที่อื่นได้.

## Visual Bank (native Standard toolbar)
- New > กำหนดชื่อ หมวด กลุ่มตัวละคร Owner @tag และคำอธิบายจริงที่ส่งเข้า Writer.
- Thumbnail = รูปตัวอย่างเท่านั้น, Reference = รูป conditioning จริง. สามารถ Upload แยกกัน หรือระบุ relative path ใน ComfyUI/input. ใช้ภาพเดียวกันได้โดยกด Use thumbnail as reference. ไฟล์ upload ผ่าน ComfyUI API ไป `input/director_studio`.
- Text only เพิ่ม rule ลง Brief; Reference only เพิ่ม still row ลง ref_plan และข้อความอ้าง @tag; Hybrid เพิ่มทั้ง still และ rule. ต้อง Save ก่อน Apply. มีหน้าต่างยืนยันและแสดงว่าเพิ่มรูปจริงหรือไม่. ไม่กด Queue, ไม่ Accept Prompt อัตโนมัติ. ต้องเปิด Refs ตรวจ mapping และ Picture Budget แล้ว Plan/Write ใหม่. หากเปลี่ยนชุดเดิม ให้ลบ row ของชุดเดิมและปิด Wardrobe Dial ที่ขัดแย้งก่อน. ระบบยังไม่ auto-prioritize wardrobe.
- Gallery ค้นหา TH/EN, กรองหมวด/cast (กำหนดเอง), Favorites, Duplicate, Edit, Delete metadata, Export/Import JSON. ไม่มีรูป built-in ที่สร้างขึ้นมั่วๆ; เริ่มจากภาพจริงของคุณ. ข้อมูลเก็บ `user/director_studio/visual_bank.json`; export JSON ไม่รวมไฟล์รูป ต้องสำรอง input ด้วย.
- ขณะนี้รับ still image เท่านั้น ยังไม่เลือก RefMod จาก Bank โดยตรง, ไม่ auto import built-in combos/scripts เป็น Gallery, และยังไม่สร้าง thumbnail อัตโนมัติ.
- ตัวอย่างสร้าง JAY — REBEL BUNNY: ใส่ภาพชุดที่ต้องการเป็น thumbnail/reference, category wardrobe, cast Male solo หรือ Any, owner @jay ตาม tag จริง, Hybrid; rule ระบุรูปทรงแจ็กเก็ตหนังดำ ฮู้ดขนสีครีมหูกระต่าย และกางเกงตามภาพ. ใช้ lock sheet จริงสำหรับ Reference ไม่ใช้ thumbnail จากภาพ render ถ้ามีองค์ประกอบอื่นรบกวน.

## Check Prompt
ตรวจบรรทัดใน retention_analysis เท่านั้น ลบได้เฉพาะบรรทัดที่เหมือนกันทุกตัวอักษร (ไม่สนช่องว่างหัวท้าย) และแจ้งเตือนคีย์เดียวกันที่เนื้อหาต่างกัน เช่น partially_preserved vs fully_preserved. ไม่เลือกสถานะให้เอง ไม่แก้รายละเอียดกล้อง การแสดง หรือบทพูด. แสดง preview ก่อนกด Apply.

## Migration / Compatibility
- คง node IDs, widget order, routes และ Render Engine ของ upstream เดิม ไม่มีการแก้ sampler, VAE, model weights หรือ audio path. ใช้ชื่อ Fork แยกจากต้นฉบับ; ไม่อนุญาตโหลดพร้อมกัน. ไม่มีการแก้ upstream ที่อยู่ใน backup.
- Companion 0.3.5 มาจาก ZIP ที่ใช้ก่อนหน้า: เก็บระบบเดิมใน `director_legacy` และ `js/director_legacy`; backend/UI route เดิมเพื่อใช้ข้อมูลเดิม. ยังมี legacy Runtime Hooks บางส่วน ไม่ใช่ rewrite native ทั้งหมด. การย้ายและทดสอบกับ ComfyUI จริงยังจำเป็น.
- Standard เพิ่ม restoration หลัง properties ถูก configure; ระบบ history/redo รุ่นเดิมยังอยู่. Native bank อาจต้องปรับ anchor หาก upstream UI เปลี่ยน; ตัวสร้างจะหยุดถ้า anchor ไม่ตรง.
- ถ้ามี Git จะบันทึก baseline ของสำเนาและ patch เป็น commit แยกใน local repo ใหม่; ไม่ push ไม่แตะ remote. บันทึก fingerprint และ upstream commit (ถ้ามี) ใน DIRECTOR_BUILD.json. การอัปเดต upstream รุ่นต่อไปให้เทียบ diff ไม่ overwrite fork.
- ใบอนุญาต MIT และ copyright ของ Sandpies ถูกคัดลอกพร้อม source ต้นฉบับ ไม่แก้ทับ. Third-party dependencies/model licenses คงแยกตามเดิม.

## Tests / limitations
ชุดทดสอบใน package เป็น local fixture tests สำหรับ builder, validation/storage, JS helper และ (ถ้ารัน) UI mock. ยังไม่ได้รัน H3 หรือ ComfyUI จริงบนเครื่องคุณ. ตรวจ Save/restore, ตัวละครใน registry, Apply hybrid และ Render workflow สั้นๆ หลังติดตั้งก่อนใช้กับงานจริง. ไม่ถือว่า production-ready หรือเสร็จครบทุก Phase.
