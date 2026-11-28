from datetime import date

from backend.retrieval import BM25Retriever
from tests.helpers import send, session


def test_policy_search_returns_only_topic_matches():
    search = BM25Retriever().search
    clock = date(2026, 11, 28)
    sources = search("Chính sách hoàn tiền và bảo hành là gì?", clock)
    assert {source.policy_id for source in sources} == {"refunds", "warranty"}
    assert all(
        "aliases:" not in source.excerpt and "aliases" not in source.model_dump() for source in sources
    )
    assert not search("Nhân viên có làm việc vào cuối tuần không?", clock)


def test_only_effective_version_can_supply_search_aliases(tmp_path):
    for version, effective, alias in (
        (1, "2025-01-01", "chính sách cũ"),
        (2, "2026-08-01", "chính sách mới"),
    ):
        (tmp_path / f"refunds-{version}.md").write_text(
            f"policy_id: refunds\nversion: {version}\neffective_date: {effective}\ntitle: Hoàn tiền\n\n"
            f"## Quy định\n<!-- aliases: {alias} -->\nNội dung v{version}.\n",
            encoding="utf-8",
        )

    search = BM25Retriever(tmp_path).search
    assert not search("Chính sách mới?", date(2026, 7, 31))
    assert search("Chính sách cũ?", date(2026, 7, 31))[0].version == 1
    assert search("Chính sách mới?", date(2026, 8, 1))[0].version == 2
    assert not search("Chính sách cũ?", date(2026, 8, 1))


def test_chat_grounds_colloquial_policy_question_and_abstains_outside_scope(client):
    chat = session(client)
    event, result = send(client, chat, "Chính sách xử lý thế nào nếu tai trái im re?")
    assert event == "final"
    assert {source["section"] for source in result["payload"]["sources"]} == {"Lỗi sản phẩm"}
    event, result = send(client, chat, "Chính sách giao bài tập của lớp thế nào?")
    assert event == "final"
    assert result["payload"]["handoff"]
    assert not result["payload"]["sources"]
