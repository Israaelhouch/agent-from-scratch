from simpleeval import simple_eval


def calculate(expression: str) -> dict:
    """Evaluate a math expression and return the result.
    Use this for any arithmetic instead of calculating in your head.
    Supports numbers, + - * / ** %, parentheses and negative numbers.
    Use parentheses to make the order of operations explicit, e.g. '(11434+12341)*412'.

    Args:
      expression: A math expression, e.g. '(23775*412)/3-18'.
    """
    try:
        result = simple_eval(expression)
    except ZeroDivisionError:
        return {"error": "Division by zero."}
    except Exception as e:
        return {"error": f"Invalid or unsupported expression '{expression}': {type(e).__name__}. "
                         "Use only numbers, + - * / ** % and parentheses."}

    if not isinstance(result, (int, float)):
        return {"error": f"Expression '{expression}' did not produce a number."}

    return {"expression": expression, "result": result}