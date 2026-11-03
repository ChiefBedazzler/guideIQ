"""Guide project shape shared by the API, the wizard, and the Word export."""

from __future__ import annotations

import html
import re
from datetime import date, datetime, timezone
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.issg import consolidate_permissions


def uid() -> str:
    return str(uuid4())


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class ChecklistItem(BaseModel):
    id: str
    label: str
    checked: bool = False
    locked: bool = False


class Step(BaseModel):
    id: str
    text: str = ""
    image_id: str | None = None
    caption: str = ""


class GuideTable(BaseModel):
    id: str
    title: str = ""
    columns: list[str] = Field(default_factory=list)
    rows: list[list[str]] = Field(default_factory=list)


class Procedure(BaseModel):
    id: str
    title: str = ""
    intro: str = ""
    not_applicable: bool = False
    not_applicable_note: str = ""
    steps: list[Step] = Field(default_factory=list)
    tables: list[GuideTable] = Field(default_factory=list)
    subsections: list[Procedure] = Field(default_factory=list)


class FaqItem(BaseModel):
    id: str
    question: str = ""
    answer: str = ""


class AppendixTopic(BaseModel):
    id: str
    title: str = ""
    body: str = ""
    steps: list[Step] = Field(default_factory=list)
    tables: list[GuideTable] = Field(default_factory=list)


class VersionRow(BaseModel):
    id: str
    version: str = ""
    date: str = ""
    reason: str = ""
    by: str = ""


class Persona(BaseModel):
    id: str
    name: str
    enabled: bool = True
    required: bool = False
    tasks: list[Procedure] = Field(default_factory=list)
    source_id: str = ""


TENANT_LEAD_IN = (
    "The solution requires a tenant that has been enabled for the following "
    "Workday Platform components:"
)
ROLES_LEAD_IN = (
    "The following roles / skills are needed for the configuration of this "
    "Built on Workday application:"
)
DEFAULT_ROLE_LABELS = [
    "Workday Security Administrator",
    "Workday Prism Administrator",
    "Workday Integration Administrator",
    "Financial subject matter expert(s)",
]
DEFAULT_ISU_INTRO = (
    "An Integration System User (ISU) is required to initiate the Business Process (BP) "
    "Orchestration step and the Review Documents step."
)
PERMISSION_COLUMNS = [
    "Domain Security Policy",
    "Operation",
]


def rich_list(lead: str, items: list[str]) -> str:
    parts = [f"<p>{html.escape(lead)}</p>"]
    clean = [item.strip() for item in items if item and item.strip()]
    if clean:
        bullets = "".join(f"<li><p>{html.escape(item)}</p></li>" for item in clean)
        parts.append(f"<ul>{bullets}</ul>")
    return "".join(parts)


def _checked_labels(items: object) -> list[str]:
    if not isinstance(items, list):
        return []
    labels: list[str] = []
    for item in items:
        if not isinstance(item, dict) or not item.get("checked"):
            continue
        label = str(item.get("label") or "").strip()
        if label:
            labels.append(label)
    return labels


def empty_permissions() -> GuideTable:
    return GuideTable(id=uid(), columns=list(PERMISSION_COLUMNS))


class IntegrationSecurity(BaseModel):
    enabled: bool = False
    intro: str = DEFAULT_ISU_INTRO
    isu_names: list[str] = Field(default_factory=list)
    security_group_name: str = ""
    source_filename: str = ""
    permissions: GuideTable = Field(default_factory=empty_permissions)

    @model_validator(mode="after")
    def consolidate_permission_rows(self) -> "IntegrationSecurity":
        columns, rows = consolidate_permissions(self.permissions.columns, self.permissions.rows)
        if columns != self.permissions.columns or rows != self.permissions.rows:
            self.permissions = self.permissions.model_copy(update={"columns": columns, "rows": rows})
        return self


class SecurityPersona(BaseModel):
    id: str
    name: str = ""
    summary: str = ""
    can_label: str = ""
    capabilities: list[str] = Field(default_factory=list)


class SecurityDomain(BaseModel):
    id: str
    name: str = ""
    purpose: str = ""
    security_group: str = ""
    access: str = ""


class SecurityDomains(BaseModel):
    enabled: bool = False
    personas: list[SecurityPersona] = Field(default_factory=list)
    domains: list[SecurityDomain] = Field(default_factory=list)


class TenantConfigItem(BaseModel):
    implementation_type: str = ""
    instances: list[str] = Field(default_factory=list)


class TenantConfig(BaseModel):
    enabled: bool = False
    source_filename: str = ""
    items: list[TenantConfigItem] = Field(default_factory=list)


class DeploymentGuide(BaseModel):
    audience: str
    purpose: str
    tenant_notes: str = ""
    accounts_enabled: bool = False
    accounts: str = ""
    roles_notes: str = ""
    package_items: list[ChecklistItem]
    integration_security: IntegrationSecurity = Field(default_factory=IntegrationSecurity)
    security_domains: SecurityDomains = Field(default_factory=SecurityDomains)
    installation: str = ""
    setup_intro: str
    tenant_config: TenantConfig = Field(default_factory=TenantConfig)
    setup_topics: list[Procedure]
    wd_config_enabled: bool = False
    wd_config_intro: str
    wd_config_topics: list[Procedure] = Field(default_factory=list)
    data_load_enabled: bool = False
    data_load: Procedure
    faqs_not_applicable: bool = False
    faqs_not_applicable_note: str = ""
    faqs: list[FaqItem] = Field(default_factory=list)
    appendix_enabled: bool = False
    appendix: list[AppendixTopic] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def migrate_prerequisite_checklists(cls, data: object) -> object:
        if not isinstance(data, dict):
            return data
        payload = dict(data)
        if "tenant_notes" not in payload and "tenant_components" in payload:
            payload["tenant_notes"] = rich_list(TENANT_LEAD_IN, _checked_labels(payload.get("tenant_components")))
        payload.pop("tenant_components", None)
        if "roles_notes" not in payload and "roles" in payload:
            payload["roles_notes"] = rich_list(ROLES_LEAD_IN, _checked_labels(payload.get("roles")))
        payload.pop("roles", None)
        topics = payload.get("setup_topics")
        if isinstance(topics, list):
            payload["setup_topics"] = [topic for topic in topics if not _blank_security_domain_topic(topic)]
        return payload


class UserGuide(BaseModel):
    audience: str
    purpose: str
    assumption: str
    personas: list[Persona]
    faqs_not_applicable: bool = False
    faqs_not_applicable_note: str = ""
    faqs: list[FaqItem] = Field(default_factory=list)
    appendix_enabled: bool = False
    appendix: list[AppendixTopic] = Field(default_factory=list)


_HTML_TAG = re.compile(r"</?[a-zA-Z][^>]*>")


def default_installation_html(app_name: str, company_name: str) -> str:
    app = html.escape((app_name or "").strip() or "the application")
    company = html.escape((company_name or "").strip() or "the company")
    return (
        f"<h1>Application Installation – {app}</h1>"
        f"<p>This section outlines prerequisites, installation, and configuration steps for the {app} in Workday.</p>"
        "<h2>✅ Prerequisites: Enabling Workday Extend Security Domains</h2>"
        "<p>Before using Workday Extend applications, ensure the following security domains are enabled and properly configured.</p>"
        "<h3>🔐 Enable Required Security Domains</h3>"
        "<ol>"
        "<li><p>Manage: App Manager</p>"
        "<ul>"
        "<li><p>Controls access to managing Workday Extend applications.</p></li>"
        "<li><p>Grants the ability to view, install, and configure apps.</p></li>"
        "</ul></li>"
        "<li><p>WQL for Workday Extend</p>"
        "<ul>"
        "<li><p>Grants access to Workday Query Language and integration.</p></li>"
        "<li><p>Grant Modify access to All Users.</p></li>"
        "<li><p>Required for standard app functionality.</p></li>"
        "</ul></li>"
        "</ol>"
        "<h2>Installing and Configuring the App Using App Manager</h2>"
        "<p>The Workday App Manager is used to install and configure Built on Workday Apps. "
        "Each app must be installed once per tenant. After installation, configuration is required.</p>"
        "<h3>Steps to Install the App:</h3>"
        "<ol>"
        "<li><p>Sign in to the tenant where you want to install the app.</p></li>"
        "<li><p>In the Workday search bar, type App Manager.</p>"
        "<ul><li><p>If your security permissions are configured correctly, it will appear as an available report.</p></li></ul>"
        "</li>"
        "<li><p>Run the App Manager report.</p>"
        "<ul><li><p>The report has two tabs:</p>"
        "<ul>"
        "<li><p>Ready to Install – Apps available for installation (with an Install link).</p></li>"
        "<li><p>Installed Apps – Apps already installed (with a Configure link).</p></li>"
        "</ul></li></ul></li>"
        f"<li><p>On the Ready to Install tab, click Install next to the {app} App.</p></li>"
        "<li><p>On the confirmation prompt, click Confirm.</p></li>"
        "</ol>"
        "<p>✅ The app is now installed but requires configuration.</p>"
        '<ol start="6">'
        "<li><p>Navigate to the Installed Apps tab.</p></li>"
        f"<li><p>Click Configure next to {app} to complete setup.</p></li>"
        "</ol>"
        "<h2>Result</h2>"
        f"<p>✅ You have successfully installed the {app} in your tenant.</p>"
        f"<p>Going forward, any time {company} updates and deploys a new version of the application, "
        "your tenant will automatically receive the latest code — no additional action required.</p>"
    )


def _notes_blank(value: str) -> bool:
    return not html.unescape(_HTML_TAG.sub("", value)).replace("\xa0", " ").strip()


def _notes_html(value: str) -> str:
    if _HTML_TAG.search(value):
        return value
    return "".join(f"<p>{html.escape(line.strip())}</p>" for line in value.splitlines() if line.strip())


def sync_user_guide_personas(project: GuideProject) -> GuideProject:
    """Copy named deployment personas into required user-guide sections."""
    section = project.deployment.security_domains
    if not section.enabled:
        return project
    named = [persona for persona in section.personas if persona.name.strip()]
    live_ids = {persona.id for persona in named}
    claimed: set[str] = set()
    changed = False
    next_personas: list[Persona] = []

    for persona in project.user_guide.personas:
        linked = next((item for item in named if item.id == persona.source_id), None) if persona.source_id else None
        if linked is not None:
            claimed.add(linked.id)
            name = linked.name.strip()
            if persona.name != name or not persona.enabled or not persona.required or persona.source_id != linked.id:
                changed = True
                persona = persona.model_copy(update={"name": name, "enabled": True, "required": True, "source_id": linked.id})
            next_personas.append(persona)
            continue
        if persona.source_id and persona.source_id not in live_ids:
            if not persona.tasks:
                changed = True
                continue
            next_personas.append(persona)
            continue
        match = next(
            (
                item
                for item in named
                if item.id not in claimed and item.name.strip().lower() == persona.name.strip().lower()
            ),
            None,
        )
        if match is not None:
            claimed.add(match.id)
            name = match.name.strip()
            if persona.name != name or not persona.enabled or not persona.required or persona.source_id != match.id:
                changed = True
                persona = persona.model_copy(
                    update={"name": name, "enabled": True, "required": True, "source_id": match.id}
                )
            next_personas.append(persona)
            continue
        next_personas.append(persona)

    for security in named:
        if security.id in claimed:
            continue
        changed = True
        next_personas.append(
            Persona(
                id=uid(),
                name=security.name.strip(),
                enabled=True,
                required=True,
                source_id=security.id,
            )
        )

    if not changed:
        return project
    project.user_guide.personas = next_personas
    return project


class GuideProject(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    app_name: str
    company_name: str = ""
    logo_id: str | None = None
    created_at: str
    updated_at: str
    related_docs: list[str] = Field(default_factory=list)
    support_name: str = ""
    support_email: str = ""
    support_notes: str = ""
    versions: list[VersionRow] = Field(default_factory=list)
    deployment: DeploymentGuide
    user_guide: UserGuide

    @model_validator(mode="before")
    @classmethod
    def migrate_installation(cls, data: object) -> object:
        if not isinstance(data, dict):
            return data
        deployment = data.get("deployment")
        if not isinstance(deployment, dict):
            return data
        payload = dict(data)
        guide = dict(deployment)
        if "installation" not in guide:
            app_name = str(payload.get("app_name") or "")
            company_name = str(payload.get("company_name") or "")
            installation = default_installation_html(app_name, company_name)
            notes = guide.get("install_notes") or ""
            if isinstance(notes, str) and not _notes_blank(notes):
                installation += "<h2>Additional installation notes</h2>" + _notes_html(notes)
            guide["installation"] = installation
        guide.pop("install_notes", None)
        payload["deployment"] = guide
        return payload

    @model_validator(mode="after")
    def sync_personas(self) -> "GuideProject":
        sync_user_guide_personas(self)
        return self


def _blank_security_domain_topic(topic: object) -> bool:
    """Drop the old empty setup topic once the optional section owns that heading."""
    if not isinstance(topic, dict):
        return False
    if str(topic.get("title") or "").strip() != "Set Up Application Security Domains":
        return False
    if topic.get("not_applicable"):
        return False
    if str(topic.get("intro") or "").strip() or str(topic.get("not_applicable_note") or "").strip():
        return False
    steps = topic.get("steps") or []
    if isinstance(steps, list):
        for step in steps:
            if isinstance(step, dict) and (str(step.get("text") or "").strip() or step.get("image_id")):
                return False
    tables = topic.get("tables") or []
    if isinstance(tables, list):
        for table in tables:
            if not isinstance(table, dict):
                continue
            for row in table.get("rows") or []:
                if isinstance(row, list) and any(str(cell or "").strip() for cell in row):
                    return False
    subsections = topic.get("subsections") or []
    return not (isinstance(subsections, list) and subsections)


def checklist(label: str, *, checked: bool = False, locked: bool = False) -> ChecklistItem:
    return ChecklistItem(id=uid(), label=label, checked=checked, locked=locked)


def procedure(title: str, *, note: str = "") -> Procedure:
    return Procedure(id=uid(), title=title, not_applicable_note=note)


def new_project(app_name: str, company_name: str = "") -> GuideProject:
    today = date.today().isoformat()
    admin_id = uid()
    user_id = uid()
    app_name = app_name.strip() or "Untitled application"
    company_name = company_name.strip()
    return GuideProject(
        id=uid(),
        app_name=app_name,
        company_name=company_name,
        created_at=now_iso(),
        updated_at=now_iso(),
        related_docs=[],
        versions=[
            VersionRow(
                id=uid(),
                version="1.0",
                date=today,
                reason="Initial release",
                by="",
            )
        ],
        deployment=DeploymentGuide(
            audience=(
                "This guide is intended to be used by technical resources involved in the "
                "installation and data loading activities for this application."
            ),
            purpose=(
                "This guide provides configuration steps for this application and is complementary to:"
            ),
            tenant_notes=rich_list(TENANT_LEAD_IN, ["Built on Workday"]),
            roles_notes=rich_list(ROLES_LEAD_IN, DEFAULT_ROLE_LABELS),
            package_items=[
                checklist("Documentation", checked=True),
                checklist("Extend Application", checked=True),
                checklist("Studio CLAR file"),
                checklist("RaaS Report Configuration"),
                checklist("Prism Pipeline Configuration"),
            ],
            installation=default_installation_html(app_name, company_name),
            setup_intro=(
                "Once the application is downloaded to the desired tenant, follow the below "
                "steps to configure the application for first time use:"
            ),
            setup_topics=[
                procedure("Set Up Domain Security Policy: WQL for Workday Extend"),
                procedure("Populate Set Up Values"),
            ],
            wd_config_intro=(
                "The following steps cover the installation steps for tenant configuration:"
            ),
            data_load=procedure(""),
        ),
        user_guide=UserGuide(
            audience=(
                "This guide is for technical resources to understand the intended navigate "
                "this application then pass this information to application users"
            ),
            purpose="This guide provides usage steps for this application and is complementary to:",
            assumption=(
                "Please note: this guide assumes that configuration of the application via the "
                "provided deployment guide has been successfully completed."
            ),
            personas=[
                Persona(id=admin_id, name="Admin", enabled=False, required=False),
                Persona(id=user_id, name="User", enabled=True, required=True),
            ],
        ),
    )
