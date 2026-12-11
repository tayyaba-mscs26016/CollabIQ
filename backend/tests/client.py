"""Test client: uses real FastAPI's TestClient when installed, otherwise drives the stub's routes directly."""
import json
import os
import re
import sys
import types
import typing

HERE = os.path.dirname(__file__)
try:
    import fastapi  # noqa: F401
    REAL = True
except ImportError:
    sys.path.insert(0, os.path.join(HERE, "stubs"))
    REAL = False


class Resp:
    def __init__(self, status, data, raw=None, headers=None):
        self.status_code, self._data, self.text, self.headers = status, data, raw, headers or {}

    def json(self):
        return self._data


def _convert(value, ann):
    if value is None:
        return None
    args = typing.get_args(ann) if isinstance(ann, types.UnionType) or typing.get_origin(ann) is typing.Union else (ann,)
    for a in args:
        if a is bool:
            return str(value).lower() in ("1", "true", "yes")
        if a is int:
            return int(value)
        if a is float:
            return float(value)
    return value


class StubClient:
    def __init__(self, app):
        from pydantic import BaseModel, ValidationError
        from fastapi import HTTPException, Request
        from fastapi.responses import Response
        self.app, self.BaseModel, self.VE, self.HE, self.Request, self.Response = app, BaseModel, ValidationError, HTTPException, Request, Response
        self.routes = []
        for method, path, fn, code in app.routes:
            rx = "^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", re.escape(path).replace(r"\{", "{").replace(r"\}", "}")) + "$"
            self.routes.append((method, re.compile(rx), fn, code))

    def _resolve(self, fn, ctx, cleanups):
        from fastapi import _Dep
        sig = inspect_sig(fn)
        kwargs = {}
        for name, p in sig.parameters.items():
            ann = p.annotation
            if isinstance(p.default, _Dep):
                dep = p.default.dependency
                if hasattr(dep, "__call__") and not inspect_isfunc(dep):  # HTTPBearer instance
                    kwargs[name] = dep(ctx["request"])
                    continue
                val = self._resolve(dep, ctx, cleanups)
                if inspect_isgen(val):
                    v = next(val)
                    cleanups.append(val)
                    val = v
                kwargs[name] = val
            elif isinstance(ann, type) and issubclass(ann, self.BaseModel):
                kwargs[name] = ann.model_validate(ctx["body"] if ctx["body"] is not None else {})
            elif ann is self.Request:
                kwargs[name] = ctx["request"]
            elif name in ctx["path"]:
                kwargs[name] = _convert(ctx["path"][name], ann)
            elif name in ctx["query"]:
                kwargs[name] = _convert(ctx["query"][name], ann)
            elif p.default is not inspect_empty():
                kwargs[name] = p.default
            else:
                raise TypeError(f"cannot resolve {name} for {fn.__name__}")
        return fn(**kwargs)

    def request(self, method, url, json_body=None, headers=None):
        path, _, qs = url.partition("?")
        query = dict(x.split("=", 1) for x in qs.split("&") if x)
        for m, rx, fn, code in self.routes:
            mt = rx.match(path)
            if m == method and mt:
                break
        else:
            return Resp(404, {"detail": "Not Found"})
        hdrs = {k.lower(): v for k, v in (headers or {}).items()}
        ctx = {"path": mt.groupdict(), "query": query, "body": json_body, "request": self.Request(hdrs)}
        cleanups = []
        try:
            out = self._resolve(fn, ctx, cleanups)
        except self.HE as e:
            return Resp(e.status_code, {"detail": e.detail})
        except self.VE as e:
            return Resp(422, {"detail": json.loads(e.json())})
        finally:
            for g in cleanups:
                try:
                    next(g)
                except StopIteration:
                    pass
        if isinstance(out, self.Response):
            return Resp(out.status_code, None, out.body, out.headers)
        data = json.loads(json.dumps(out, default=str)) if out is not None else None
        return Resp(code, data)

    def get(self, url, headers=None): return self.request("GET", url, None, headers)
    def post(self, url, json=None, headers=None): return self.request("POST", url, json, headers)
    def put(self, url, json=None, headers=None): return self.request("PUT", url, json, headers)
    def patch(self, url, json=None, headers=None): return self.request("PATCH", url, json, headers)
    def delete(self, url, headers=None): return self.request("DELETE", url, None, headers)


def inspect_sig(fn):
    import inspect
    return inspect.signature(fn, eval_str=True)


def inspect_isfunc(x):
    import inspect
    return inspect.isfunction(x) or inspect.ismethod(x)


def inspect_isgen(x):
    import inspect
    return inspect.isgenerator(x)


def inspect_empty():
    import inspect
    return inspect.Parameter.empty


def make_client(app):
    if REAL:
        from fastapi.testclient import TestClient
        return TestClient(app)
    return StubClient(app)
