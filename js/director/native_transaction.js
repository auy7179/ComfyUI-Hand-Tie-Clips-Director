/* Transaction boundary for AI Assist only; Native writer/restore adapters own writes. */
export function assertSnapshot(read,expected,label){
 const actual=read();
 const diff=Object.keys(expected).filter(k=>actual[k]!==expected[k]);
 if(diff.length)throw Error(label+': '+diff.join(', '));
}
export function transactNative({read,before,expected,write,restore}){
 if(typeof read!=='function'||typeof write!=='function'||typeof restore!=='function')throw Error('Native transaction adapter unavailable');
 assertSnapshot(read,before,'Native state changed before Apply');
 try{write();assertSnapshot(read,expected,'Native Apply readback mismatch')}
 catch(error){
  try{restore(before);assertSnapshot(read,before,'Native rollback readback mismatch')}
  catch(rollback){throw Error('Native Apply failed: '+error.message+'; ROLLBACK NOT VERIFIED: '+rollback.message+' — stop and restore saved workflow')}
  throw Error('Native Apply failed; original state restored: '+error.message);
 }
}
