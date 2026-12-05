"""Real Streamlit runtime checks; CI installs Streamlit via the dev environment."""
import pytest

pytest.importorskip("streamlit", reason="Streamlit is required for actual dashboard runtime tests")
from streamlit.testing.v1 import AppTest  # noqa: E402


@pytest.mark.parametrize("dso,downside,capex", [
    (False, False, False), (True, False, False), (False, True, False), (False, False, True),
    (True, True, False), (True, False, True), (False, True, True), (True, True, True),
])
def test_dashboard_scenarios(dso, downside, capex):
    app = AppTest.from_file("app.py").run(timeout=30)
    assert not app.exception
    for toggle, value in zip(app.toggle, [dso, downside, capex]):
        toggle.set_value(value)
    app.run(timeout=30)
    assert not app.exception
    assert len(app.metric) == 4
    assert len(app.tabs) == 4
    assert "Clearer cash decisions" in app.title[0].value
