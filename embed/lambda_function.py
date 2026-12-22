import base64
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

INSTANCE = os.environ["INSTANCE_URL"]
WORKSPACE = os.environ["WORKSPACE_ID"]
DASHBOARD = os.environ["DASHBOARD_ID"]
AUTH = base64.b64encode(
    f"{os.environ['SERVICE_PRINCIPAL_ID']}:{os.environ['SERVICE_PRINCIPAL_SECRET']}".encode()
).decode()

# Reuse a token across invocations; refresh when less than 10 minutes remain
REFRESH_MARGIN = 600
_cache = {"token": None, "expires_at": 0}


def _request(url, headers, body=None):
    data = urllib.parse.urlencode(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode())


def _form_post(params):
    return _request(
        f"{INSTANCE}/oidc/v1/token?o={WORKSPACE}",
        {"Content-Type": "application/x-www-form-urlencoded", "Authorization": f"Basic {AUTH}"},
        params,
    )


def _new_scoped_token():
    # 1. Token with the dashboards scope
    oidc = _form_post({"grant_type": "client_credentials", "scope": "dashboards"})

    # 2. Token info for the published dashboard
    query = urllib.parse.urlencode({
        "o": WORKSPACE,
        "external_viewer_id": "dashboard-web",  # label for audit logs, no personal data
        "external_value": "public",
    })
    info = _request(
        f"{INSTANCE}/api/2.0/lakeview/dashboards/{DASHBOARD}/published/tokeninfo?{query}",
        {"Authorization": f"Bearer {oidc['access_token']}"},
    )

    # 3. Scoped token limited to this dashboard
    params = dict(info)
    details = params.pop("authorization_details", None)
    params.update({"grant_type": "client_credentials", "authorization_details": json.dumps(details)})
    scoped = _form_post(params)
    return scoped["access_token"], int(scoped.get("expires_in", 3600))


def lambda_handler(event, context):
    now = time.time()
    try:
        if not _cache["token"] or now > _cache["expires_at"] - REFRESH_MARGIN:
            token, lifetime = _new_scoped_token()
            _cache.update(token=token, expires_at=now + lifetime)
        status, body = 200, {"token": _cache["token"]}
    except Exception as exc:  # logged to CloudWatch, not shown to the visitor
        print("token error:", repr(exc))
        status, body = 502, {"error": "token unavailable"}
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json", "Cache-Control": "no-store"},
        "body": json.dumps(body),
    }
