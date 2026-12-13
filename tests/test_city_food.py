from core.data_loader import load_city
from core.food_catalogue import food_catalogue
from core.meal_planning import qualifies
from core.rest_planning import is_break
from core.comfort import ComfortPolicy
from core.models import Activity

def test_varanasi_food_prices_preserved():
    assert food_catalogue(load_city()[1]) == {'F01':(100,'breakfast'),'F02':(100,'snack'),'F03':(120,'snack'),'F04':(120,'snack'),'F05':(100,'breakfast'),'F06':(250,'lunch'),'F07':(100,'breakfast')}

def test_jaipur_food_catalogue():
    assert food_catalogue(load_city('jaipur')[1]) == {'JF01':(80,'breakfast'),'JF02':(300,'lunch'),'JF03':(150,'snack'),'JF04':(80,'snack'),'JF05':(350,'dinner'),'JF06':(100,'snack')}

def test_same_id_different_city_metadata():
    a=load_city()[1]['F01'].model_copy(update={'estimated_cost_inr':175.25,'meal_category':'dinner'})
    assert food_catalogue({'F01':a}) == {'F01':(175.25,'dinner')}

def test_city_meal_and_rest_classification():
    p=ComfortPolicy(enabled=True).resolved('balanced')
    assert not is_break('F01',30,p,{})
    assert is_break('JF01',45,p,{'JF01':(300,'lunch')})
    assert qualifies('JF01',720,765,'lunch',p.meals['lunch'],{'JF01':(300,'lunch')})
