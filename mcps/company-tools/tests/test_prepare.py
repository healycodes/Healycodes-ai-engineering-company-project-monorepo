from prepare import prepare, public_address

EXAMPLE = "JWT_SECRET_KEY=\nMCP_API_EMAIL=mcp-server@nexova.dev\nMCP_RESOURCE=\nMCP_PORT=8765\n"


def test_it_fills_in_only_what_is_empty():
    text, filled = prepare("JWT_SECRET_KEY=mine\nLLM_API_KEY=my-key\nMCP_API_PASSWORD=\n", EXAMPLE, "http://localhost:8765/mcp")
    lines = dict(line.split("=", 1) for line in text.splitlines())
    assert (lines["JWT_SECRET_KEY"], lines["LLM_API_KEY"]) == ("mine", "my-key")
    assert len(lines["MCP_API_PASSWORD"]) > 30 and lines["MCP_API_EMAIL"] == "mcp-server@nexova.dev"
    assert "JWT_SECRET_KEY" not in filled and text.count("MCP_API_PASSWORD=") == 1
    assert prepare(text, EXAMPLE, "http://localhost:8765/mcp") == (text, [])


def test_it_takes_two_settings_from_the_api():
    text, _ = prepare("LLM_API_KEY=mine\nDATABASE_URL=\n", EXAMPLE, "x", "LLM_API_KEY=other\nDATABASE_URL=postgresql://db\nRESEND_API_KEY=no\n")
    assert "LLM_API_KEY=mine\n" in text and "DATABASE_URL=postgresql://db\n" in text and "RESEND" not in text


def test_the_address():
    assert public_address({}) == "http://localhost:8765/mcp"
    assert public_address({"CODESPACE_NAME": "happy-pie"}) == "https://happy-pie-8765.app.github.dev/mcp"
