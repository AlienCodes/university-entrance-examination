"""Retain the dated history and independent reading examples in the history selection."""
HISTORY=(1,2,3,4,5,6,7,8,14,15,16,17,18,19,20,21,22,23,25,26,27,28,29)
def select(pid,rows):
    if pid!='C3T1P1':return rows
    assert len(rows)==29 and [r['n'] for r in rows]==list(range(1,30))
    return [dict(rows[number-1],n=i,source_no=number) for i,number in enumerate(HISTORY,1)]
