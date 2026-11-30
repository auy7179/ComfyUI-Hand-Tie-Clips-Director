import {readFile} from 'node:fs/promises';
const m=await import('data:text/javascript;base64,'+Buffer.from(await readFile(new URL('../js/director/production_intent.js',import.meta.url))).toString('base64'));
let n=0;const check=(x,l)=>{if(!x)throw Error(l);n++};
for(const brief of ['30 วินาที แต่ละ Hop ไม่เกิน 12 วินาที','30 วิ แบ่ง Hop ละไม่เกิน 12 วิ','30 วิ ไม่เกิน 12 วิ ต่อ Hop','30 seconds max per hop 12 seconds','30 seconds each hop at most 12 seconds','๓๐ วิ ไม่เกิน ๑๒ วิ ต่อ Hop','30 seconds at most 12 s per hop']){
 const x=m.readDuration(brief);check(x?.target===30&&x.maxHop===12&&!x.ambiguous,brief);
}
for(const brief of ['แต่ละ Hop ไม่เกิน 12 วิ','30 วิ แต่ละ Hop ไม่เกิน 12.5 วิ','30 วิ แต่ละ Hop ไม่เกิน 4 วิ','30 วิ แต่ละ Hop ไม่เกิน 12 วิ Hop ละไม่เกิน 10 วิ','30 วิ Hop 2 ใช้ 7 วิ','20-30 วิ','ไม่เกิน 30 วิ'])check(m.readDuration(brief)?.ambiguous,brief);
check(m.readDuration('แสงอุ่น')===null,'no duration');
console.log('PASS '+n+' timing-intent 3.0.1 assertions');
