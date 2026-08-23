from __future__ import annotations

from typing import Any

from neo4j import GraphDatabase

from ..config import env_value
from ..models import PlatformConfig
from .base import GraphAdapter


class BoltAdapter(GraphAdapter):
    def __init__(self, cfg: PlatformConfig):
        super().__init__(cfg.key, cfg.display_name)
        raw = cfg.raw
        self.dialect = raw.get("dialect", cfg.key)
        uri = env_value(raw.get("uri_env"))
        user = env_value(raw.get("user_env"), required=False, default="") or ""
        password = env_value(raw.get("password_env"), required=False, default="") or ""
        self.database = raw.get("database") or None
        auth = (user, password) if user or password else None
        self.driver = GraphDatabase.driver(uri, auth=auth, max_connection_pool_size=64)

    def ping(self) -> None:
        self.driver.verify_connectivity()
        with self._session() as session:
            session.run("RETURN 1 AS ok").consume()

    def close(self) -> None:
        self.driver.close()

    def reset(self) -> None:
        with self._session() as session:
            session.run("MATCH (n) DETACH DELETE n").consume()

    def setup_schema(self) -> None:
        queries = self._schema_queries()
        with self._session() as session:
            for query in queries:
                try:
                    session.run(query).consume()
                except Exception as exc:
                    message = str(exc).lower()
                    if "already exists" in message or "equivalent index" in message:
                        continue
                    # A non-idempotency schema error is fatal: silently benchmarking an
                    # unindexed lookup would make the comparison invalid.
                    raise RuntimeError(f"Schema setup failed on {self.key}: {query}: {exc}") from exc

    def load_nodes(self, rows: list[dict]) -> None:
        query = """
        UNWIND $rows AS row
        CREATE (:User {id: row.id, bucket: row.bucket, cohort: row.cohort, benchmark_value: 0})
        """
        with self._session() as session:
            session.run(query, rows=rows).consume()

    def load_relationships(self, rows: list[dict]) -> None:
        query = """
        UNWIND $rows AS row
        MATCH (a:User {id: row.src}), (b:User {id: row.dst})
        CREATE (a)-[:TRUSTS]->(b)
        """
        with self._session() as session:
            session.run(query, rows=rows).consume()

    def counts(self) -> tuple[int, int]:
        with self._session() as session:
            nodes = session.run("MATCH (n:User) RETURN count(n) AS c").single()["c"]
            rels = session.run("MATCH ()-[r:TRUSTS]->() RETURN count(r) AS c").single()["c"]
        return int(nodes), int(rels)

    def point_lookup(self, user_id: int) -> Any:
        with self._session() as session:
            return session.run(
                "MATCH (u:User {id: $id}) RETURN u.id AS id",
                id=user_id,
            ).single()

    def filtered_lookup(self, bucket: int, limit: int) -> Any:
        with self._session() as session:
            return list(session.run(
                "MATCH (u:User {bucket: $bucket}) RETURN u.id AS id LIMIT $limit",
                bucket=bucket,
                limit=limit,
            ))

    def traversal(self, user_id: int, depth: int) -> Any:
        if depth not in (1, 2, 3):
            raise ValueError("depth must be 1, 2, or 3")
        query = {
            1: "MATCH (:User {id:$id})-[:TRUSTS*1..1]->(v:User) RETURN count(v) AS c",
            2: "MATCH (:User {id:$id})-[:TRUSTS*2..2]->(v:User) RETURN count(v) AS c",
            3: "MATCH (:User {id:$id})-[:TRUSTS*3..3]->(v:User) RETURN count(v) AS c",
        }[depth]
        with self._session() as session:
            return session.run(query, id=user_id).single()

    def aggregation(self) -> Any:
        with self._session() as session:
            return list(session.run(
                "MATCH (u:User) RETURN u.bucket AS bucket, count(*) AS users "
                "ORDER BY users DESC, bucket ASC"
            ))

    def mixed_read(self, user_id: int) -> Any:
        return self.traversal(user_id, 2)

    def mixed_write(self, user_id: int, value: int) -> Any:
        with self._session() as session:
            return session.run(
                "MATCH (u:User {id:$id}) SET u.benchmark_value=$value RETURN u.id AS id",
                id=user_id,
                value=value,
            ).single()

    def _session(self):
        return self.driver.session(database=self.database) if self.database else self.driver.session()

    def _schema_queries(self) -> list[str]:
        if self.dialect == "cognodb":
            return [
                "CREATE INDEX FOR (u:User) ON (u.id)",
                "CREATE INDEX FOR (u:User) ON (u.bucket)",
            ]
        if self.dialect == "memgraph":
            return [
                "CREATE INDEX ON :User(id)",
                "CREATE INDEX ON :User(bucket)",
            ]
        return [
            "CREATE INDEX graphbench_user_id IF NOT EXISTS FOR (u:User) ON (u.id)",
            "CREATE INDEX graphbench_user_bucket IF NOT EXISTS FOR (u:User) ON (u.bucket)",
        ]
