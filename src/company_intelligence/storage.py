"""SQLite persistence for the Company Intelligence v1 foundation."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Type, TypeVar, Union

from . import schemas
from .schemas import AssuranceDecision, Record, Run, RunStatus, TransitionEvent


T = TypeVar("T", bound=Record)


class CompanyIntelligenceStore:
    """Small, explicit repository for durable run records and audit history."""

    _TABLES: Dict[Type[Record], str] = {
        schemas.Company: "companies",
        schemas.ClientProfile: "client_profiles",
        schemas.CampaignVersion: "campaign_versions",
        schemas.CampaignSelection: "campaign_selections",
        schemas.CampaignBrief: "campaign_briefs",
        schemas.CampaignFramework: "campaign_frameworks",
        schemas.CampaignPlanSelection: "campaign_plan_selections",
        schemas.ClaySystemDesign: "clay_system_designs",
        schemas.Run: "runs",
        schemas.YQuestion: "y_questions",
        schemas.Criterion: "criteria",
        schemas.EvidenceRequirement: "evidence_requirements",
        schemas.KnownFact: "known_facts",
        schemas.KnownFactCoverage: "known_fact_coverages",
        schemas.XCandidate: "x_candidates",
        schemas.XBundle: "x_bundles",
        schemas.CapabilityGap: "capability_gaps",
        schemas.EvidenceRecord: "evidence_records",
        schemas.Assessment: "assessments",
        schemas.AssuranceDecision: "assurance_decisions",
        schemas.TransitionEvent: "transition_events",
    }

    def __init__(self, database_path: Union[Path, str]) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def _connection(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def initialize(self) -> None:
        """Create the minimal relational index plus canonical JSON payloads."""
        statements = [
            "CREATE TABLE IF NOT EXISTS companies (id TEXT PRIMARY KEY, name TEXT NOT NULL, payload TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS client_profiles (id TEXT PRIMARY KEY, name TEXT NOT NULL, payload TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS campaign_versions (id TEXT PRIMARY KEY, name TEXT NOT NULL, client_id TEXT, payload TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS campaign_selections (id TEXT PRIMARY KEY, client_id TEXT NOT NULL, company_id TEXT, status TEXT NOT NULL, payload TEXT NOT NULL, FOREIGN KEY(client_id) REFERENCES client_profiles(id), FOREIGN KEY(company_id) REFERENCES companies(id))",
            "CREATE TABLE IF NOT EXISTS campaign_briefs (id TEXT PRIMARY KEY, campaign_id TEXT NOT NULL, payload TEXT NOT NULL, FOREIGN KEY(campaign_id) REFERENCES campaign_versions(id))",
            "CREATE TABLE IF NOT EXISTS campaign_frameworks (id TEXT PRIMARY KEY, campaign_id TEXT NOT NULL UNIQUE, payload TEXT NOT NULL, FOREIGN KEY(campaign_id) REFERENCES campaign_versions(id))",
            "CREATE TABLE IF NOT EXISTS campaign_plan_selections (id TEXT PRIMARY KEY, campaign_id TEXT NOT NULL UNIQUE, payload TEXT NOT NULL, FOREIGN KEY(campaign_id) REFERENCES campaign_versions(id))",
            "CREATE TABLE IF NOT EXISTS clay_system_designs (id TEXT PRIMARY KEY, campaign_id TEXT NOT NULL UNIQUE, plan_selection_id TEXT NOT NULL, payload TEXT NOT NULL, FOREIGN KEY(campaign_id) REFERENCES campaign_versions(id), FOREIGN KEY(plan_selection_id) REFERENCES campaign_plan_selections(id))",
            "CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, company_id TEXT NOT NULL, campaign_id TEXT NOT NULL, status TEXT NOT NULL, payload TEXT NOT NULL, FOREIGN KEY(company_id) REFERENCES companies(id), FOREIGN KEY(campaign_id) REFERENCES campaign_versions(id))",
            "CREATE TABLE IF NOT EXISTS y_questions (id TEXT PRIMARY KEY, run_id TEXT NOT NULL, payload TEXT NOT NULL, FOREIGN KEY(run_id) REFERENCES runs(id))",
            "CREATE TABLE IF NOT EXISTS criteria (id TEXT PRIMARY KEY, y_id TEXT NOT NULL, payload TEXT NOT NULL, FOREIGN KEY(y_id) REFERENCES y_questions(id))",
            "CREATE TABLE IF NOT EXISTS evidence_requirements (id TEXT PRIMARY KEY, c_id TEXT NOT NULL, payload TEXT NOT NULL, FOREIGN KEY(c_id) REFERENCES criteria(id))",
            "CREATE TABLE IF NOT EXISTS known_facts (id TEXT PRIMARY KEY, run_id TEXT NOT NULL, fact_key TEXT NOT NULL, payload TEXT NOT NULL, FOREIGN KEY(run_id) REFERENCES runs(id))",
            "CREATE TABLE IF NOT EXISTS known_fact_coverages (id TEXT PRIMARY KEY, run_id TEXT NOT NULL, evidence_requirement_id TEXT NOT NULL, payload TEXT NOT NULL, FOREIGN KEY(run_id) REFERENCES runs(id), FOREIGN KEY(evidence_requirement_id) REFERENCES evidence_requirements(id))",
            "CREATE TABLE IF NOT EXISTS x_candidates (id TEXT PRIMARY KEY, provider TEXT NOT NULL, payload TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS x_bundles (id TEXT PRIMARY KEY, run_id TEXT NOT NULL, status TEXT NOT NULL, payload TEXT NOT NULL, FOREIGN KEY(run_id) REFERENCES runs(id))",
            "CREATE TABLE IF NOT EXISTS capability_gaps (id TEXT PRIMARY KEY, run_id TEXT NOT NULL, evidence_requirement_id TEXT NOT NULL, payload TEXT NOT NULL, FOREIGN KEY(run_id) REFERENCES runs(id), FOREIGN KEY(evidence_requirement_id) REFERENCES evidence_requirements(id))",
            "CREATE TABLE IF NOT EXISTS evidence_records (id TEXT PRIMARY KEY, run_id TEXT NOT NULL, x_id TEXT NOT NULL, status TEXT NOT NULL, payload TEXT NOT NULL, FOREIGN KEY(run_id) REFERENCES runs(id), FOREIGN KEY(x_id) REFERENCES x_candidates(id))",
            "CREATE TABLE IF NOT EXISTS assessments (id TEXT PRIMARY KEY, run_id TEXT NOT NULL, c_id TEXT NOT NULL, y_id TEXT NOT NULL, payload TEXT NOT NULL, FOREIGN KEY(run_id) REFERENCES runs(id), FOREIGN KEY(c_id) REFERENCES criteria(id), FOREIGN KEY(y_id) REFERENCES y_questions(id))",
            "CREATE TABLE IF NOT EXISTS assurance_decisions (id TEXT PRIMARY KEY, run_id TEXT NOT NULL, action TEXT NOT NULL, payload TEXT NOT NULL, FOREIGN KEY(run_id) REFERENCES runs(id))",
            "CREATE TABLE IF NOT EXISTS transition_events (id TEXT PRIMARY KEY, run_id TEXT NOT NULL, timestamp TEXT NOT NULL, payload TEXT NOT NULL, FOREIGN KEY(run_id) REFERENCES runs(id))",
            "CREATE INDEX IF NOT EXISTS idx_transitions_run_timestamp ON transition_events(run_id, timestamp)",
        ]
        with self._connection() as connection:
            for statement in statements:
                connection.execute(statement)
            campaign_columns = {row["name"] for row in connection.execute("PRAGMA table_info(campaign_versions)")}
            if "client_id" not in campaign_columns:
                connection.execute("ALTER TABLE campaign_versions ADD COLUMN client_id TEXT")
            connection.execute("CREATE INDEX IF NOT EXISTS idx_campaign_versions_client ON campaign_versions(client_id)")
            selection_columns = {row["name"]: row for row in connection.execute("PRAGMA table_info(campaign_selections)")}
            if selection_columns.get("company_id") and selection_columns["company_id"]["notnull"]:
                connection.execute(
                    "CREATE TABLE campaign_selections_migrating (id TEXT PRIMARY KEY, client_id TEXT NOT NULL, "
                    "company_id TEXT, status TEXT NOT NULL, payload TEXT NOT NULL, "
                    "FOREIGN KEY(client_id) REFERENCES client_profiles(id), FOREIGN KEY(company_id) REFERENCES companies(id))"
                )
                connection.execute(
                    "INSERT INTO campaign_selections_migrating (id, client_id, company_id, status, payload) "
                    "SELECT id, client_id, company_id, status, payload FROM campaign_selections"
                )
                connection.execute("DROP TABLE campaign_selections")
                connection.execute("ALTER TABLE campaign_selections_migrating RENAME TO campaign_selections")

    def save(self, record: T) -> T:
        """Persist one contract; duplicate IDs are rejected rather than overwritten."""
        table = self._TABLES[type(record)]
        payload = record.to_dict()
        identifier = self._identifier(record)
        columns = self._index_columns(record, payload)
        names = ["id", *columns.keys(), "payload"]
        values = [identifier, *columns.values(), json.dumps(payload, sort_keys=True)]
        placeholders = ", ".join("?" for _ in names)
        with self._connection() as connection:
            connection.execute(
                "INSERT INTO {} ({}) VALUES ({})".format(table, ", ".join(names), placeholders), values
            )
        return record

    def get(self, record_type: Type[T], identifier: str) -> Optional[T]:
        table = self._TABLES[record_type]
        with self._connection() as connection:
            row = connection.execute("SELECT payload FROM {} WHERE id = ?".format(table), (identifier,)).fetchone()
        return record_type.from_dict(json.loads(row["payload"])) if row else None

    def list_for_run(self, record_type: Type[T], run_id: str) -> List[T]:
        table = self._TABLES[record_type]
        if record_type not in {schemas.YQuestion, schemas.KnownFact, schemas.KnownFactCoverage, schemas.XBundle, schemas.CapabilityGap, schemas.EvidenceRecord, schemas.Assessment, schemas.AssuranceDecision, schemas.TransitionEvent}:
            raise ValueError("{} is not directly owned by a run".format(record_type.__name__))
        with self._connection() as connection:
            rows = connection.execute("SELECT payload FROM {} WHERE run_id = ? ORDER BY rowid".format(table), (run_id,)).fetchall()
        return [record_type.from_dict(json.loads(row["payload"])) for row in rows]

    def list_by(self, record_type: Type[T], field_name: str, value: str) -> List[T]:
        """Read related records through a supported relational field."""
        table = self._TABLES[record_type]
        allowed_fields = {
            schemas.CampaignVersion: {"client_id"},
            schemas.CampaignBrief: {"campaign_id"},
            schemas.CampaignFramework: {"campaign_id"},
            schemas.CampaignPlanSelection: {"campaign_id"},
            schemas.ClaySystemDesign: {"campaign_id"},
            schemas.Criterion: {"y_id"},
            schemas.EvidenceRequirement: {"c_id"},
        }
        if field_name not in allowed_fields.get(record_type, set()):
            raise ValueError("{} cannot be queried by {}".format(record_type.__name__, field_name))
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT payload FROM {} WHERE {} = ? ORDER BY rowid".format(table, field_name), (value,)
            ).fetchall()
        return [record_type.from_dict(json.loads(row["payload"])) for row in rows]

    def record_transition(self, event: TransitionEvent, next_status: Optional[RunStatus] = None) -> TransitionEvent:
        """Append an immutable audit event and optionally move the run's current state."""
        self.save(event)
        if next_status is not None:
            run = self.get(Run, event.run_id)
            if run is None:
                raise ValueError("Cannot transition an unknown run: {}".format(event.run_id))
            run.status = next_status
            run.updated_at = event.timestamp
            if next_status in {RunStatus.COMPLETED, RunStatus.STOPPED}:
                run.completed_at = event.timestamp
            self._replace(run)
        return event

    def charge_run(self, run_id: str, amount: float) -> Run:
        """Record an actual execution cost without allowing a run to exceed its budget."""
        if amount < 0:
            raise ValueError("Execution cost cannot be negative")
        run = self.get(Run, run_id)
        if run is None:
            raise ValueError("Cannot charge an unknown run: {}".format(run_id))
        if run.budget_used + amount > run.budget:
            raise ValueError("Execution would exceed the run budget")
        run.budget_used += amount
        run.updated_at = schemas.now_utc()
        self._replace(run)
        return run

    def update(self, record: T) -> T:
        """Replace current state for a record while preserving its existing identity."""
        if isinstance(record, (schemas.CampaignFramework, schemas.CampaignPlanSelection, schemas.ClaySystemDesign)):
            raise ValueError("Approved campaign frameworks and selected plans are immutable; use a new campaign version")
        self._replace(record)
        return record

    def apply_assurance_decision(self, decision: AssuranceDecision) -> AssuranceDecision:
        """Persist a decision, update run state, and append its audit transition."""
        run = self.get(Run, decision.run_id)
        if run is None:
            raise ValueError("Cannot decide an unknown run: {}".format(decision.run_id))
        self.save(decision)
        previous_status = run.status
        run.current_assurance_action = decision.action
        run.updated_at = decision.created_at
        if decision.action.value.startswith("stop_"):
            run.status = RunStatus.COMPLETED
            run.final_outcome = decision.action.value
            run.completed_at = decision.created_at
        else:
            run.status = RunStatus.ACTIVE
        self._replace(run)
        self.save(TransitionEvent(
            run_id=run.run_id, from_state=previous_status.value, to_state=decision.action.value,
            reason=decision.reason, affected_object_ids=[decision.decision_id],
            cost_delta=decision.additional_cost, decision_author="assurance_engine",
        ))
        return decision

    def run_history(self, run_id: str) -> List[TransitionEvent]:
        return self.list_for_run(schemas.TransitionEvent, run_id)

    def _replace(self, record: T) -> None:
        table = self._TABLES[type(record)]
        payload = record.to_dict()
        identifier = self._identifier(record)
        columns = self._index_columns(record, payload)
        assignments = ["{} = ?".format(name) for name in columns] + ["payload = ?"]
        with self._connection() as connection:
            connection.execute(
                "UPDATE {} SET {} WHERE id = ?".format(table, ", ".join(assignments)),
                [*columns.values(), json.dumps(payload, sort_keys=True), identifier],
            )

    @staticmethod
    def _identifier(record: Record) -> str:
        names = {
            schemas.Company: "company_id",
            schemas.ClientProfile: "client_id",
            schemas.CampaignVersion: "campaign_id",
            schemas.CampaignSelection: "selection_id",
            schemas.CampaignBrief: "brief_id",
            schemas.CampaignFramework: "framework_id",
            schemas.CampaignPlanSelection: "plan_selection_id",
            schemas.ClaySystemDesign: "design_id",
            schemas.Run: "run_id",
            schemas.YQuestion: "y_id",
            schemas.Criterion: "c_id",
            schemas.EvidenceRequirement: "evidence_requirement_id",
            schemas.KnownFact: "fact_id",
            schemas.KnownFactCoverage: "coverage_id",
            schemas.XCandidate: "x_id",
            schemas.XBundle: "bundle_id",
            schemas.CapabilityGap: "gap_id",
            schemas.EvidenceRecord: "e_id",
            schemas.Assessment: "assessment_id",
            schemas.AssuranceDecision: "decision_id",
            schemas.TransitionEvent: "transition_id",
        }
        return getattr(record, names[type(record)])

    @staticmethod
    def _index_columns(record: Record, payload: Dict[str, Any]) -> Dict[str, Any]:
        if isinstance(record, schemas.Company): return {"name": payload["name"]}
        if isinstance(record, schemas.ClientProfile): return {"name": payload["name"]}
        if isinstance(record, schemas.CampaignVersion): return {"name": payload["name"], "client_id": payload["client_id"]}
        if isinstance(record, schemas.CampaignSelection): return {"client_id": payload["client_id"], "company_id": payload["company_id"], "status": payload["status"]}
        if isinstance(record, schemas.CampaignBrief): return {"campaign_id": payload["campaign_id"]}
        if isinstance(record, schemas.CampaignFramework): return {"campaign_id": payload["campaign_id"]}
        if isinstance(record, schemas.CampaignPlanSelection): return {"campaign_id": payload["campaign_id"]}
        if isinstance(record, schemas.ClaySystemDesign): return {"campaign_id": payload["campaign_id"], "plan_selection_id": payload["plan_selection_id"]}
        if isinstance(record, schemas.Run): return {"company_id": payload["company_id"], "campaign_id": payload["campaign_id"], "status": payload["status"]}
        if isinstance(record, schemas.YQuestion): return {"run_id": payload["run_id"]}
        if isinstance(record, schemas.Criterion): return {"y_id": payload["y_id"]}
        if isinstance(record, schemas.EvidenceRequirement): return {"c_id": payload["c_id"]}
        if isinstance(record, schemas.KnownFact): return {"run_id": payload["run_id"], "fact_key": payload["fact_key"]}
        if isinstance(record, schemas.KnownFactCoverage): return {"run_id": payload["run_id"], "evidence_requirement_id": payload["evidence_requirement_id"]}
        if isinstance(record, schemas.XCandidate): return {"provider": payload["provider"]}
        if isinstance(record, schemas.XBundle): return {"run_id": payload["run_id"], "status": payload["status"]}
        if isinstance(record, schemas.CapabilityGap): return {"run_id": payload["run_id"], "evidence_requirement_id": payload["evidence_requirement_id"]}
        if isinstance(record, schemas.EvidenceRecord): return {"run_id": payload["run_id"], "x_id": payload["x_id"], "status": payload["execution_status"]}
        if isinstance(record, schemas.Assessment): return {"run_id": payload["run_id"], "c_id": payload["c_id"], "y_id": payload["y_id"]}
        if isinstance(record, schemas.AssuranceDecision): return {"run_id": payload["run_id"], "action": payload["action"]}
        if isinstance(record, schemas.TransitionEvent): return {"run_id": payload["run_id"], "timestamp": payload["timestamp"]}
        raise TypeError("Unsupported record type: {}".format(type(record).__name__))
