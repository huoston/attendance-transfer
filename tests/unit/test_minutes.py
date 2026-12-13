import math

import pytest

from attendance_transfer.core.minutes import normalize_minutes


@pytest.mark.parametrize("raw,value",[(180,180),(180.0,180),("180",180),(" 180 ",180),("0",0),("0015",15),("\u00a015\u00a0",15),(0,0)])
def test_valid_minutes_have_integer_semantics(raw,value):
    result=normalize_minutes(raw)
    assert result.valid and result.value==value


@pytest.mark.parametrize("raw",[-1,"-1","12.5",12.5,"180 min","1e2","12,5","unknown",True,False,float('nan'),float('inf'),float('-inf'),"１８０","١٨٠"])
def test_ambiguous_minutes_are_not_coerced(raw):
    result=normalize_minutes(raw)
    assert result.state=="invalid" and result.value is None


@pytest.mark.parametrize("raw,state",[(None,"empty"),("","empty"),("  ","empty"),("--","placeholder"),(" -- ","placeholder")])
def test_empty_and_placeholder_are_distinct_from_explicit_zero(raw,state):
    result=normalize_minutes(raw)
    assert result.state==state and not result.valid
