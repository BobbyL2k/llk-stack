"""Check cache counters only after the route demonstrates the intended behavior."""

from typing import Literal

from ..core import Text
from ..profiles.probe import ProbeProfile
from .context import user
from .runner import Answer, Probe, Trial, exact
from .tools import LIST, function, inventory


def _history(t: Trial) -> tuple[str, Text, Text]:
    # Two routes can share an engine. Do not pre-warm the next route's test.
    code = t.marker(f"cache/{t.cache_namespace}")
    prefix = f"Reference label {code}. Ignore the filler below.\n" + " word" * 1400
    return code, user(prefix), Text("model", "OK")


def _hit(cold: Answer, warm: Answer) -> bool | None:
    prior, count = cold.usage.cached_tokens, warm.usage.cached_tokens
    size, warm_size = cold.usage.input_tokens, warm.usage.input_tokens
    if (
        type(prior) is not int
        or type(count) is not int
        or type(size) is not int
        or type(warm_size) is not int
    ):
        return None
    if (
        min(size, warm_size) <= 0
        or not 0 <= count <= warm_size
        or not 0 <= prior < size / 2
    ):
        return None
    return count - prior >= size / 2


def cache(mode: Literal["prefix", "identical", "continuation"]) -> Probe:
    async def run(t: Trial) -> None:
        code, prefix, ack = _history(t)
        async with t.open_client(ProbeProfile()) as client:
            session = client.session()
            session.append(prefix, ack)
            prompt = "Repeat only the reference label. Request A"
            if mode == "continuation":
                session.append(user("Reply with only READY."))
                cold = await t.check(
                    "initial turn", session, exact("READY"), control=True
                )
                session.append(
                    user("What was the reference label? Return its value alone.")
                )
                warm = session
            else:
                warm = session.fork()
                session.append(user(prompt))
                warm.append(user(prompt if mode == "identical" else prompt[:-1] + "B"))
                cold = await t.check("read prefix", session, exact(code), control=True)

            def hit(answer: Answer) -> bool | None:
                return _hit(cold, answer) if exact(code)(answer) else None

            await t.check("reuse at least half the original prompt", warm, hit)

    description = {
        "prefix": "Reuse a long prefix after the suffix changes",
        "identical": "Reuse an identical request",
        "continuation": "Reuse the previous turn after generation",
    }
    return Probe(f"{mode}_cache", description[mode], run)


def tool_cache(mode: Literal["stable", "expanded", "deferred"]) -> Probe:
    async def run(t: Trial) -> None:
        code, prefix, ack = _history(t)
        stock = function("stock_" + t.marker("stock").lower(), "Read stock.")
        price = function("price_" + t.marker("price").lower(), "Read price.")
        profile = ProbeProfile()
        if mode == "deferred":
            await t.ask(
                "both names eager",
                stock,
                price,
                LIST,
                check=inventory(stock, price),
                control=True,
            )
            profile = ProbeProfile(deferred_tools=frozenset({price.name}))
        async with t.open_client(profile) as client:
            parent = client.session()
            parent.append(stock, prefix, ack, user("Reply with only READY."))
            cold = await t.check("initial turn", parent, exact("READY"), control=True)
            branch = parent.fork()
            if mode != "stable":
                branch.append(price)
            branch.append(
                user(
                    "Return the reference label followed by all currently available function names. Separate items by one space. No other text. Do not call functions."
                )
            )

            def hit(answer: Answer) -> bool | None:
                words = answer.text.split()
                if answer.calls or not words or words[0] != code:
                    return None
                names = sorted(words[1:])
                both = sorted([stock.name, price.name])
                if mode == "deferred" and names == both:
                    return False
                if names != (both if mode == "expanded" else [stock.name]):
                    return None
                return _hit(cold, answer)

            await t.check("expected tool visibility and prefix reuse", branch, hit)

    description = {
        "stable": "Reuse a fork with the same tools",
        "expanded": "Reuse a fork after adding an eager tool",
        "deferred": "Keep an added tool hidden and reuse the fork",
    }
    return Probe(f"{mode}_tool_cache", description[mode], run)


CACHE = (
    cache("prefix"),
    cache("identical"),
    cache("continuation"),
    tool_cache("stable"),
    tool_cache("expanded"),
    tool_cache("deferred"),
)
