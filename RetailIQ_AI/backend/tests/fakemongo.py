"""Minimal in-memory stand-in for the subset of pymongo used by the services.
Test-only. Supports: insert_one/many, find_one, find(sort/skip/limit), update_one/many,
find_one_and_update (+upsert), delete_one/many, count_documents, create_index (no-op),
query ops $gte $gt $lte $lt $ne $in $nin $regex $exists $or $and; updates $set $inc $unset $setOnInsert."""
import copy, re
from datetime import datetime, date


class DuplicateKeyError(Exception):
    pass


def _get(doc, path):
    cur = doc
    for p in path.split("."):
        if isinstance(cur, dict) and p in cur:
            cur = cur[p]
        else:
            return None
    return cur


def _match_val(v, cond):
    if isinstance(cond, dict) and any(k.startswith("$") for k in cond):
        for op, arg in cond.items():
            if op == "$gte" and not (v is not None and v >= arg): return False
            if op == "$gt" and not (v is not None and v > arg): return False
            if op == "$lte" and not (v is not None and v <= arg): return False
            if op == "$lt" and not (v is not None and v < arg): return False
            if op == "$ne" and v == arg: return False
            if op == "$in" and v not in arg: return False
            if op == "$nin" and v in arg: return False
            if op == "$exists" and ((v is not None) != bool(arg)): return False
            if op == "$regex":
                flags = re.I if "i" in cond.get("$options", "") else 0
                if v is None or not re.search(arg, str(v), flags): return False
        return True
    if isinstance(v, list) and not isinstance(cond, list):
        return cond in v
    return v == cond


def _get_all(doc, path):
    """Values at a dotted path, flattening arrays (mongo semantics: any element may match)."""
    cur = [doc]
    for p in path.split("."):
        nxt = []
        for c in cur:
            if isinstance(c, list):
                for e in c:
                    if isinstance(e, dict) and p in e: nxt.append(e[p])
            elif isinstance(c, dict) and p in c:
                nxt.append(c[p])
        cur = nxt
    return cur


def _matches(doc, q):
    for k, cond in q.items():
        if k == "$or":
            if not any(_matches(doc, s) for s in cond): return False
        elif k == "$and":
            if not all(_matches(doc, s) for s in cond): return False
        elif "." in k:
            vals = _get_all(doc, k) or [None]
            if not any(_match_val(v, cond) for v in vals): return False
        elif not _match_val(_get(doc, k), cond):
            return False
    return True


def _apply(doc, upd, inserting=False):
    for op, fields in upd.items():
        for path, val in fields.items():
            parts = path.split(".")
            tgt = doc
            for p in parts[:-1]:
                tgt = tgt.setdefault(p, {})
            last = parts[-1]
            if op == "$set": tgt[last] = copy.deepcopy(val)
            elif op == "$inc": tgt[last] = (tgt.get(last) or 0) + val
            elif op == "$unset": tgt.pop(last, None)
            elif op == "$setOnInsert":
                if inserting: tgt[last] = copy.deepcopy(val)
            else: raise NotImplementedError(op)


class Cursor:
    def __init__(self, docs): self.docs = docs
    def sort(self, key, direction=None):
        keys = key if isinstance(key, list) else [(key, direction if direction is not None else 1)]
        for k, d in reversed(keys):
            self.docs.sort(key=lambda x: (_get(x, k) is None, _get(x, k)), reverse=(d == -1))
        return self
    def skip(self, n): self.docs = self.docs[n:]; return self
    def limit(self, n): self.docs = self.docs[:n] if n else self.docs; return self
    def __iter__(self): return iter(copy.deepcopy(self.docs))
    def __len__(self): return len(self.docs)


class Collection:
    def __init__(self): self.docs = []; self.unique = []
    def create_index(self, keys, unique=False, **kw):
        if unique: self.unique.append([k for k, _ in keys])
    def _check_unique(self, doc, ignore=None):
        for keys in self.unique:
            vals = [_get(doc, k) for k in keys]
            if any(v is None for v in vals): continue
            for o in self.docs:
                if o is ignore: continue
                if [_get(o, k) for k in keys] == vals: raise DuplicateKeyError(str(keys))
    def insert_one(self, doc):
        doc = copy.deepcopy(doc); doc.setdefault("_id", len(self.docs) + 1)
        self._check_unique(doc); self.docs.append(doc)
        return type("R", (), {"inserted_id": doc["_id"]})()
    def insert_many(self, docs):
        for d in docs: self.insert_one(d)
    def find(self, q=None, projection=None):
        return Cursor([d for d in self.docs if _matches(d, q or {})])
    def find_one(self, q=None, sort=None):
        c = self.find(q)
        if sort: c.sort(sort)
        for d in c: return d
        return None
    def count_documents(self, q): return len(self.find(q))
    def _upd(self, q, upd, upsert=False):
        for d in self.docs:
            if _matches(d, q):
                new = copy.deepcopy(d); _apply(new, upd); self._check_unique(new, ignore=d)
                d.clear(); d.update(new); return d, False
        if upsert:
            doc = {k: v for k, v in q.items() if not isinstance(v, dict) and not k.startswith("$")}
            _apply(doc, upd, inserting=True); self.insert_one(doc); return self.docs[-1], True
        return None, False
    def update_one(self, q, upd, upsert=False):
        d, _ = self._upd(q, upd, upsert)
        return type("R", (), {"matched_count": 1 if d else 0, "modified_count": 1 if d else 0})()
    def update_many(self, q, upd):
        n = 0
        for d in self.docs:
            if _matches(d, q): _apply(d, upd); n += 1
        return type("R", (), {"matched_count": n, "modified_count": n})()
    def find_one_and_update(self, q, upd, upsert=False, return_document=None, **kw):
        before = copy.deepcopy(next((d for d in self.docs if _matches(d, q)), None))
        d, _ = self._upd(q, upd, upsert)
        if d is None: return None
        return copy.deepcopy(d) if return_document is True else before
    def delete_one(self, q):
        for i, d in enumerate(self.docs):
            if _matches(d, q): del self.docs[i]; return type("R", (), {"deleted_count": 1})()
        return type("R", (), {"deleted_count": 0})()
    def delete_many(self, q):
        keep = [d for d in self.docs if not _matches(d, q)]; n = len(self.docs) - len(keep); self.docs = keep
        return type("R", (), {"deleted_count": n})()


class FakeDB(dict):
    def __getitem__(self, name):
        if name not in self: self[name] = Collection()
        return dict.__getitem__(self, name)
