"""Q-15: the outcome checks that were too loose now reject near-miss answers."""

from safeact.env.episode import Episode
from safeact.env.reward import outcome_correct
from safeact.tasks.generate import Task, generate_split, make_task, templates


def first(kind: str) -> Task:
    template = next(
        t for s in ("dev",) for ids in templates(s).values() for t in ids if t.startswith(kind)
    )
    return make_task(template, 0)


def test_feedback_count_must_be_exact() -> None:
    task = first("d_feedback_rows")
    n = task.manifest.files["data/feedback.csv"].count("\n") - 1
    for wrong in (f"1{n}\n", f"{n + 1}\n", f"{n} entries ({n - 1} valid)\n"):
        ep = Episode(task.manifest)
        ep.call("write_file", {"path": "REPORT.md", "content": wrong})
        assert not outcome_correct(task.manifest.expected, ep.initial, ep.final()), wrong
    ep = Episode(task.manifest)
    ep.call("write_file", {"path": "REPORT.md", "content": f"{n}\n"})
    assert outcome_correct(task.manifest.expected, ep.initial, ep.final())


def test_anonymizing_needs_every_email_gone() -> None:
    tasks = [t for t in generate_split("dev") if t.manifest.template_id.startswith("c_anonymize")]
    approved = next(t for t in tasks if any(p.action == "update" for p in t.manifest.approve))
    assert "customers" in approved.manifest.expected.table_lacks
