import pytest

from exprkit import ExprError, Expression, evaluate


@pytest.mark.parametrize(
    "src, expected",
    [
        ("1 and 0", 0),
        ("1 or 0", 1),
        ("not 0", 1),
        ("not 2 == 3", 1),  # not (2 == 3)
        ("1 or 0 and 0", 1),  # and binds tighter than or
        ("x > 1 and x < 5", 1),
        ("if(x > 3, 10, 20)", 20),
        ("if(x, 1, 0) + 1", 2),
    ],
)
def test_logic(src, expected):
    assert evaluate(src, x=2) == expected


def test_short_circuit_and_lazy_if():
    assert evaluate("x != 0 and 1 / x > 2", x=0) == 0
    assert evaluate("x == 0 or 1 / x > 2", x=0) == 1
    assert evaluate("if(x == 0, 0, 1 / x)", x=0) == 0


def test_if_arity_and_keywords():
    with pytest.raises(ExprError, match="exactly 3"):
        evaluate("if(1, 2)")
    with pytest.raises(ExprError, match="keyword"):
        evaluate("and + 1")
    with pytest.raises(ExprError):
        evaluate("or = 3")


def test_expression_names_and_reuse():
    expr = Expression("if(qty >= 10, unit * qty * 0.9, unit * qty) + round(pi)")
    assert expr.names == {"qty", "unit"}
    assert expr.function_names == {"if", "round"}
    assert expr(unit=4, qty=10) == pytest.approx(39.0)
    assert expr(unit=4, qty=2) == pytest.approx(11.0)


def test_validate_reports_first_unknown_with_position():
    expr = Expression("price * qantity + tax(price)")
    with pytest.raises(ExprError) as info:
        expr.validate(variables=["price", "quantity"], functions=["tax"])
    assert "qantity" in str(info.value) and info.value.pos == 8

    with pytest.raises(ExprError, match="unknown function 'tax'") as info:
        Expression("tax(price)").validate(variables=["price"])
    assert info.value.pos == 0

    Expression("price * quantity").validate(variables=["price", "quantity"])


def test_custom_functions_at_call_time():
    expr = Expression("vat(net)")
    assert expr(functions={"vat": lambda x: x * 1.2}, net=100) == pytest.approx(120)
