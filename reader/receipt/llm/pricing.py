"""List prices in USD per million tokens (input, output). Unknown models are priced at zero."""
PRICE_PER_MILLION = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-opus-5-5": (4.0, 20.0),
}


def cost_usd(model: str, tokens_in: int, tokens_out: int) -> float:
    price_in, price_out = PRICE_PER_MILLION.get(model, (0.0, 0.0))
    return (tokens_in * price_in + tokens_out * price_out) / 1e6
