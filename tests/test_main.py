from src.market_research.main import main


def test_main_output(capsys) -> None:
    main()

    captured = capsys.readouterr()

    assert "MARKET RESEARCH ANALYSIS" in captured.out
    assert "Customer Service AI" in captured.out
    assert "Competitors found: 3" in captured.out
    assert "Maple Support AI" in captured.out
    assert "knowledge search" in captured.out
