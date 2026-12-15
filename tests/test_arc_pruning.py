from algorithms.optimizer import arc_possible


def test_directed_and_inclusive():
    matrix={'a':{'b':10},'b':{'a':20}}
    assert arc_possible(matrix,['a'],['b'],10)
    assert not arc_possible(matrix,['b'],['a'],10)
    assert not arc_possible(matrix,['a'],['b'],9)


def test_flexible_locations_and_missing_routes():
    matrix={'a':{'c':30},'b':{'c':5,'d':None}}
    assert arc_possible(matrix,['a','b'],['c','d'],5)
    assert not arc_possible(matrix,['a','b'],['c','d'],4)
    assert not arc_possible(matrix,['a'],['a'],-1)
