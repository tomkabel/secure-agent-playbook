# API security examples

Vulnerable and fixed forms for the categories in [plays/api-security-review.md](../plays/api-security-review.md). The code is illustrative and is not to be run against a target.

Contents: [API1](#api12023-broken-object-level-authorization) · [API2](#api22023-broken-authentication) · [API3](#api32023-broken-object-property-level-authorization) · [API4](#api42023-unrestricted-resource-consumption) · [API5](#api52023-broken-function-level-authorization) · [API6](#api62023-unrestricted-access-to-sensitive-business-flows) · [API7](#api72023-server-side-request-forgery) · [API8](#api82023-security-misconfiguration) · [API9](#api92023-improper-inventory-management) · [API10](#api102023-unsafe-consumption-of-apis)

## API1:2023 Broken object level authorization

The fix puts the owner in the lookup, so a foreign ID and a missing ID give the same answer. Django:

```python
from django.shortcuts import get_object_or_404
from shop.models import Order


def get_order_vulnerable(request, order_id):
    return get_object_or_404(Order, id=order_id)


def get_order_fixed(request, order_id):
    return get_object_or_404(Order, id=order_id, owner=request.user)
```

## API2:2023 Broken authentication

`jwt.decode` reads claims without checking the signature. The fix pins the algorithm, issuer and audience, and the server sets the session cookie, because script cannot set `HttpOnly`. Node.js with `jsonwebtoken` and Express:

```javascript
const jwt = require("jsonwebtoken");

function claimsVulnerable(token) {
  return jwt.decode(token);
}

function claimsFixed(token, publicKey) {
  const claims = jwt.verify(token, publicKey, {
    algorithms: ["RS256"],
    issuer: "https://id.example.test",
    audience: "orders-api",
  });
  if (typeof claims.exp !== "number") throw new Error("expiry required");
  return claims;
}

function loginVulnerable(res, sessionId) {
  res.json({ sessionId }); // the client keeps it in localStorage
}

function loginFixed(res, sessionId) {
  res.setHeader(
    "Set-Cookie",
    `__Host-session=${sessionId}; HttpOnly; Secure; SameSite=Strict; Path=/`
  );
  res.status(204).end();
}
```

## API3:2023 Broken object property level authorization

`__all__` returns every column and accepts every column on write, including `role`. Django REST framework:

```python
from rest_framework import serializers
from accounts.models import User


class UserSerializerVulnerable(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = "__all__"


class UserSerializerFixed(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "display_name", "email", "role"]
        read_only_fields = ["id", "role"]
```

## API4:2023 Unrestricted resource consumption

nginx. `limit_req_zone` belongs in `http`; a zone does nothing until a `limit_req` uses it. The vulnerable form is the same `location` without the four limit directives.

```nginx
events {}
http {
    limit_req_zone $binary_remote_addr zone=login:10m rate=5r/m;

    server {
        listen 8080;

        location = /login {
            limit_req zone=login burst=5 nodelay;
            limit_req_status 429;
            client_max_body_size 16k;
            proxy_read_timeout 10s;
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
```

AWS CloudFormation. Without `MethodSettings` the stage relies on account-level throttling, which all APIs in the account and Region share. Quote `'*'`: unquoted, YAML reads it as an alias marker. The first stage is vulnerable, the second fixed.

```yaml
Resources:
  StageVulnerable:
    Type: AWS::ApiGateway::Stage
    Properties:
      RestApiId: {Ref: Api}
      DeploymentId: {Ref: Deployment}
      StageName: v1-open
  StageFixed:
    Type: AWS::ApiGateway::Stage
    Properties:
      RestApiId: {Ref: Api}
      DeploymentId: {Ref: Deployment}
      StageName: v1
      MethodSettings:
        - ResourcePath: '/*'
          HttpMethod: '*'
          ThrottlingRateLimit: 50
          ThrottlingBurstLimit: 100
```

## API5:2023 Broken function level authorization

Authentication alone lets any logged-in user call the administrator operation. The role must come from the verified session, not from the request. Express:

```javascript
const express = require("express");

function requireRole(role) {
  return (req, res, next) => {
    if (!req.user || req.user.role !== role) {
      return res.status(403).json({ error: "forbidden" });
    }
    return next();
  };
}

function routesVulnerable(authenticate, deleteUser) {
  const router = express.Router();
  router.delete("/users/:id", authenticate, deleteUser);
  return router;
}

function routesFixed(authenticate, deleteUser) {
  const router = express.Router();
  router.delete("/users/:id", authenticate, requireRole("admin"), deleteUser);
  return router;
}
```

## API6:2023 Unrestricted access to sensitive business flows

A count followed by an insert lets parallel requests pass the same check. The fix locks the buyer's row, so requests for one account run one at a time. A per-account limit does not stop one person with many accounts; that needs sign-up and device controls. Django:

```python
from django.contrib.auth import get_user_model
from django.db import transaction
from shop.models import Purchase

LIMIT = 4


def buy_vulnerable(user, item):
    if Purchase.objects.filter(buyer=user, item=item).count() >= LIMIT:
        raise ValueError("purchase limit reached")
    return Purchase.objects.create(buyer=user, item=item)


def buy_fixed(user, item):
    with transaction.atomic():
        get_user_model().objects.select_for_update().get(pk=user.pk)
        if Purchase.objects.filter(buyer=user, item=item).count() >= LIMIT:
            raise ValueError("purchase limit reached")
        return Purchase.objects.create(buyer=user, item=item)
```

## API7:2023 Server-side request forgery

A prefix check accepts `https://images.partner.example.attacker.test/`. The fix compares the parsed host, rebuilds the URL from the checked parts and does not follow redirects. It suits a fixed set of trusted hosts. If users may name any host, resolve and check the address at connection time or send the traffic through an egress proxy; a check before the request is open to DNS rebinding.

```python
from urllib.parse import urlsplit

import requests

ALLOWED_HOSTS = {"images.partner.example"}


def fetch_vulnerable(url):
    if not url.startswith("https://images.partner.example"):
        raise ValueError("destination not allowed")
    return requests.get(url, timeout=5)


def fetch_fixed(url):
    parts = urlsplit(url)
    if (
        parts.scheme != "https"
        or parts.hostname not in ALLOWED_HOSTS
        or parts.port not in (None, 443)
    ):
        raise ValueError("destination not allowed")
    safe_url = f"https://{parts.hostname}{parts.path}"
    if parts.query:
        safe_url += f"?{parts.query}"
    return requests.get(safe_url, timeout=5, allow_redirects=False)
```

## API8:2023 Security misconfiguration

With `origin: true` the `cors` middleware reflects whatever `Origin` the request carries, so with `credentials: true` any site can read responses made with the victim's cookies.

```javascript
const cors = require("cors");

const corsVulnerable = cors({ origin: true, credentials: true });

const corsFixed = cors({
  origin: ["https://app.example.test"],
  credentials: true,
});
```

## API9:2023 Improper inventory management

Kong declarative configuration. Plugins attached to one route do not protect its older sibling. The first document is vulnerable; the fix removes the retired route (or gives it the same plugins while clients migrate).

```yaml
_format_version: "3.0"
services:
  - name: orders
    url: http://orders.internal:3000
    routes:
      - name: orders-v1
        paths: ["/v1/orders"]
      - name: orders-v2
        paths: ["/v2/orders"]
        plugins:
          - name: jwt
---
_format_version: "3.0"
services:
  - name: orders
    url: http://orders.internal:3000
    routes:
      - name: orders-v2
        paths: ["/v2/orders"]
        plugins:
          - name: jwt
```

## API10:2023 Unsafe consumption of APIs

A webhook handler that trusts the body accepts forged and replayed events. The fix checks an HMAC over the timestamp and raw body, rejects old timestamps and records event IDs. Header names and the signed string differ per provider; follow the provider's specification. `seen_ids` stands for a store with an atomic insert.

```python
import hashlib
import hmac
import json
import time


def handle_vulnerable(body):
    return json.loads(body)


def handle_fixed(secret, body, timestamp, signature, seen_ids):
    expected = hmac.new(
        secret, timestamp.encode() + b"." + body, hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(expected.encode(), signature.encode()):
        raise ValueError("bad signature")
    if abs(time.time() - int(timestamp)) > 300:
        raise ValueError("stale event")
    event = json.loads(body)
    if not seen_ids.insert_if_absent(event["id"]):
        raise ValueError("replayed event")
    return event
```
