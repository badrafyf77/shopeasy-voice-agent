import jwt
import pytest
from shopeasy.core.tokens import TokenService

SECRET = "test-secret-" + "x" * 32


class Clock:
    def __init__(self, t=1_800_000_000):
        self.t = t

    def __call__(self):
        return self.t


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def svc(clock):
    return TokenService(SECRET, ttl_min=15, now=clock)


def test_anonymous_token_is_read_only_with_no_customer(svc):
    claims = svc.verify(svc.issue("call-1"))
    assert (claims.call_id, claims.customer_id, claims.scopes, claims.write_orders) == (
        "call-1",
        None,
        frozenset({"read"}),
        (),
    )


def test_verified_customer_token(svc):
    claims = svc.verify(svc.issue("call-1", customer_id="C001"))
    assert claims.customer_id == "C001" and claims.scopes == {"read"}


def test_second_factor_adds_write_scope_bound_to_those_orders(svc):
    claims = svc.verify(svc.issue("call-1", customer_id="C001", write_orders=["SE-100001"]))
    assert claims.scopes == {"read", "write"} and claims.write_orders == ("SE-100001",)


def test_write_orders_need_a_verified_customer(svc):
    with pytest.raises(ValueError):
        svc.issue("call-1", write_orders=["SE-100001"])


def test_system_token(svc):
    assert "system" in svc.verify(svc.issue("workflow", system=True)).scopes


def test_token_expires_after_15_minutes(svc, clock):
    token = svc.issue("call-1", customer_id="C001")
    clock.t += 15 * 60 - 1
    svc.verify(token)
    clock.t += 2
    with pytest.raises(jwt.ExpiredSignatureError):
        svc.verify(token)


@pytest.mark.parametrize(
    "forge",
    [
        lambda claims: jwt.encode(claims, "another-secret-" + "y" * 32, algorithm="HS256"),
        lambda claims: jwt.encode(claims | {"aud": "someone-else"}, SECRET, algorithm="HS256"),
        lambda claims: jwt.encode(claims | {"iss": "attacker"}, SECRET, algorithm="HS256"),
        lambda claims: jwt.encode(claims, None, algorithm="none"),
        lambda claims: jwt.encode(claims | {"customer_id": "C002"}, SECRET, algorithm="HS256")[:-2] + "xx",
    ],
    ids=["wrong-secret", "wrong-audience", "wrong-issuer", "alg-none", "tampered"],
)
def test_forged_tokens_are_rejected(svc, forge):
    claims = jwt.decode(svc.issue("call-1", customer_id="C001"), options={"verify_signature": False})
    with pytest.raises(jwt.InvalidTokenError):
        svc.verify(forge(claims))


def test_short_secret_is_refused():
    with pytest.raises(ValueError):
        TokenService("short")
