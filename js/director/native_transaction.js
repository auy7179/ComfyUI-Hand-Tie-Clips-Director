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

/* Undo owns only the fields supported by the R2 restore adapter. Later user
 * changes to other captured settings are kept, not silently reverted. */
export function restoreExpected(current,backup){
 const out={...current};
 for(const k of ['shot_plan','ref_plan','master_audio_file','master_audio_start_s','mode'])out[k]=backup[k];
 return out;
}
