from __future__ import annotations

from typing import Any

from arango import ArangoClient

from ..config import env_value
from ..models import PlatformConfig
from .base import GraphAdapter


class ArangoAdapter(GraphAdapter):
    def __init__(self, cfg: PlatformConfig):
        super().__init__(cfg.key, cfg.display_name)
        raw = cfg.raw
        url = env_value(raw.get("url_env"))
        db_name = env_value(raw.get("database_env"), default="graphbench") or "graphbench"
        user = env_value(raw.get("user_env"), default="root") or "root"
        password = env_value(raw.get("password_env"), required=False, default="") or ""
        self.client = ArangoClient(hosts=url)
        sys_db = self.client.db("_system", username=user, password=password)
        if not sys_db.has_database(db_name):
            sys_db.create_database(db_name)
        self.db = self.client.db(db_name, username=user, password=password)
        self.graph_name = raw.get("graph_name", "graphbench")
        self.graph = None
        self.users = None
        self.trusts = None

    def ping(self) -> None:
        list(self.db.aql.execute("RETURN 1"))

    def close(self) -> None:
        self.client.close()

    def reset(self) -> None:
        if self.db.has_graph(self.graph_name):
            self.db.delete_graph(self.graph_name, drop_collections=True)
        self.graph = self.db.create_graph(self.graph_name)
        self.users = self.graph.create_vertex_collection("users")
        self.trusts = self.graph.create_edge_definition(
            edge_collection="trusts",
            from_vertex_collections=["users"],
            to_vertex_collections=["users"],
        )

    def setup_schema(self) -> None:
        assert self.users is not None
        self.users.add_index({"type": "persistent", "fields": ["id"], "unique": True})
        self.users.add_index({"type": "persistent", "fields": ["bucket"], "unique": False})

    def load_nodes(self, rows: list[dict]) -> None:
        assert self.users is not None
        docs = [{"_key": str(r["id"]), **r, "benchmark_value": 0} for r in rows]
        self.users.insert_many(docs, overwrite=False, silent=True)

    def load_relationships(self, rows: list[dict]) -> None:
        assert self.trusts is not None
        docs = [{"_from": f"users/{r['src']}", "_to": f"users/{r['dst']}"} for r in rows]
        self.trusts.insert_many(docs, overwrite=False, silent=True)

    def counts(self) -> tuple[int, int]:
        n = list(self.db.aql.execute("RETURN LENGTH(users)"))[0]
        r = list(self.db.aql.execute("RETURN LENGTH(trusts)"))[0]
        return int(n), int(r)

    def point_lookup(self, user_id: int) -> Any:
        return list(self.db.aql.execute(
            "FOR u IN users FILTER u.id == @id LIMIT 1 RETURN u.id",
            bind_vars={"id": user_id},
        ))

    def filtered_lookup(self, bucket: int, limit: int) -> Any:
        return list(self.db.aql.execute(
            "FOR u IN users FILTER u.bucket == @bucket LIMIT @limit RETURN u.id",
            bind_vars={"bucket": bucket, "limit": limit},
        ))

    def traversal(self, user_id: int, depth: int) -> Any:
        if depth not in (1, 2, 3):
            raise ValueError("depth must be 1, 2, or 3")
        q = {
            1: "FOR v IN 1..1 OUTBOUND @start trusts COLLECT WITH COUNT INTO c RETURN c",
            2: "FOR v IN 2..2 OUTBOUND @start trusts COLLECT WITH COUNT INTO c RETURN c",
            3: "FOR v IN 3..3 OUTBOUND @start trusts COLLECT WITH COUNT INTO c RETURN c",
        }[depth]
        return list(self.db.aql.execute(q, bind_vars={"start": f"users/{user_id}"}))

    def aggregation(self) -> Any:
        return list(self.db.aql.execute(
            "FOR u IN users COLLECT bucket = u.bucket WITH COUNT INTO users "
            "SORT users DESC, bucket ASC RETURN {bucket, users}"
        ))

    def mixed_read(self, user_id: int) -> Any:
        return self.traversal(user_id, 2)

    def mixed_write(self, user_id: int, value: int) -> Any:
        return list(self.db.aql.execute(
            "FOR u IN users FILTER u.id == @id UPDATE u WITH {benchmark_value:@value} IN users RETURN NEW.id",
            bind_vars={"id": user_id, "value": value},
        ))

    def footprint(self) -> dict[str, Any]:
        return {"observable": False, "notes": "record instance metrics from vendor console separately"}
