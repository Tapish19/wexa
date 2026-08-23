from __future__ import annotations

from typing import Any

from falkordb import FalkorDB

from ..config import env_value
from ..models import PlatformConfig
from .base import GraphAdapter


class FalkorAdapter(GraphAdapter):
    def __init__(self, cfg: PlatformConfig):
        super().__init__(cfg.key, cfg.display_name)
        raw = cfg.raw
        host = env_value(raw.get("host_env"))
        port = int(env_value(raw.get("port_env"), default="6379") or 6379)
        user = env_value(raw.get("user_env"), required=False, default=None)
        password = env_value(raw.get("password_env"), required=False, default=None)
        ssl = (env_value(raw.get("ssl_env"), required=False, default="false") or "false").lower() == "true"
        self.client = FalkorDB(host=host, port=port, username=user or None, password=password or None, ssl=ssl)
        self.graph_name = raw.get("graph_name", "graphbench")
        self.graph = self.client.select_graph(self.graph_name)

    def ping(self) -> None:
        self.graph.query("RETURN 1 AS ok")

    def close(self) -> None:
        self.client.close()

    def reset(self) -> None:
        try:
            self.graph.delete()
        except Exception:
            pass
        self.graph = self.client.select_graph(self.graph_name)

    def setup_schema(self) -> None:
        self.graph.create_node_range_index("User", "id")
        self.graph.create_node_range_index("User", "bucket")

    def load_nodes(self, rows: list[dict]) -> None:
        self.graph.query(
            "UNWIND $rows AS row CREATE (:User {id:row.id,bucket:row.bucket,cohort:row.cohort,benchmark_value:0})",
            params={"rows": rows},
        )

    def load_relationships(self, rows: list[dict]) -> None:
        self.graph.query(
            "UNWIND $rows AS row MATCH (a:User {id:row.src}),(b:User {id:row.dst}) CREATE (a)-[:TRUSTS]->(b)",
            params={"rows": rows},
        )

    def counts(self) -> tuple[int, int]:
        n = self.graph.ro_query("MATCH (n:User) RETURN count(n)").result_set[0][0]
        r = self.graph.ro_query("MATCH ()-[r:TRUSTS]->() RETURN count(r)").result_set[0][0]
        return int(n), int(r)

    def point_lookup(self, user_id: int) -> Any:
        return self.graph.ro_query("MATCH (u:User {id:$id}) RETURN u.id", {"id": user_id}).result_set

    def filtered_lookup(self, bucket: int, limit: int) -> Any:
        return self.graph.ro_query(
            "MATCH (u:User {bucket:$bucket}) RETURN u.id LIMIT $limit",
            {"bucket": bucket, "limit": limit},
        ).result_set

    def traversal(self, user_id: int, depth: int) -> Any:
        if depth not in (1, 2, 3):
            raise ValueError("depth must be 1, 2, or 3")
        q = {
            1: "MATCH (:User {id:$id})-[:TRUSTS*1..1]->(v:User) RETURN count(v)",
            2: "MATCH (:User {id:$id})-[:TRUSTS*2..2]->(v:User) RETURN count(v)",
            3: "MATCH (:User {id:$id})-[:TRUSTS*3..3]->(v:User) RETURN count(v)",
        }[depth]
        return self.graph.ro_query(q, {"id": user_id}).result_set

    def aggregation(self) -> Any:
        return self.graph.ro_query(
            "MATCH (u:User) RETURN u.bucket, count(*) AS users ORDER BY users DESC, u.bucket ASC"
        ).result_set

    def mixed_read(self, user_id: int) -> Any:
        return self.traversal(user_id, 2)

    def mixed_write(self, user_id: int, value: int) -> Any:
        return self.graph.query(
            "MATCH (u:User {id:$id}) SET u.benchmark_value=$value RETURN u.id",
            {"id": user_id, "value": value},
        ).result_set

    def footprint(self) -> dict[str, Any]:
        try:
            info = self.graph.memory()
            return {"observable": True, "graph_memory": info}
        except Exception:
            return super().footprint()
