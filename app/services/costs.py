from app.config import PRICE_PER_1M_INPUT, PRICE_PER_1M_OUTPUT


def cost_usd(input_tokens: int, output_tokens: int) -> float:
    return (input_tokens * PRICE_PER_1M_INPUT + output_tokens * PRICE_PER_1M_OUTPUT) / 1_000_000