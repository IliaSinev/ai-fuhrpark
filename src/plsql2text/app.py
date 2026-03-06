# Streamlit Web UI for PLSQL2Text
# Run with: streamlit run src/plsql2text/app.py

import streamlit as st
import os
from pathlib import Path
from dotenv import load_dotenv
from plsql2text.parsers.sql_parser import SQLParser
from plsql2text.analyzers.domain_analyzer import DomainAnalyzer

# ------------------------------------------------------------
# Shim: DomainAnalysis-Ersatz, falls der Analyzer eine Feature-Liste liefert
# ------------------------------------------------------------
class DomainAnalysisShim:
    def __init__(self, workflows, business_context="", user_roles=None, business_rules=None):
        self.workflows = workflows
        self.business_context = business_context or ""
        self.user_roles = user_roles or []
        self.business_rules = business_rules or []

def coerce_domain_analysis(x):
    if isinstance(x, list):
        return DomainAnalysisShim(workflows=x)
    if isinstance(x, dict):
        return DomainAnalysisShim(
            workflows=x.get("workflows", x.get("features", [])),
            business_context=x.get("business_context", ""),
            user_roles=x.get("user_roles", []),
            business_rules=x.get("business_rules", []),
        )
    if hasattr(x, "workflows"):
        return x
    return DomainAnalysisShim(workflows=[])

# ------------------------------------------------------------
# Hilfsfunktionen für Darstellung
# ------------------------------------------------------------
def format_user_story_header_md(s: dict) -> str:
    name = s.get("name") or s.get("story_id") or "User Story"
    story_text = s.get("story", "")
    derived = s.get("derived_from", [])
    derived_str = ", ".join(derived) if isinstance(derived, list) else (derived or "")
    lines = []
    lines.append(f"### 📝 User Story: {name}")
    if story_text:
        lines.append(story_text)
    if derived_str:
        lines.append(f"_Abgeleitet von:_ {derived_str}")
    return "\n\n".join(lines)

def format_scenario_block_md(scn: dict) -> str:
    title = scn.get("title") or scn.get("scenario_id") or "Szenario"
    given = scn.get("given", []) or []
    when = scn.get("when", [])  # kann Liste oder String sein
    then = scn.get("then", []) or []
    derived = scn.get("derived_from", [])
    derived_str = ", ".join(derived) if isinstance(derived, list) else (derived or "")

    when_list = when if isinstance(when, (list, tuple)) else ([when] if when else [])

    lines = []
    lines.append(f"#### 🧪 Gherkin-Szenario: {title}")
    if derived_str:
        lines.append(f"_Abgeleitet von:_ {derived_str}")
    lines.append("")
    if given:
        lines.append("**Given:**")
        for g in given:
            lines.append(f"- {g}")
        lines.append("")
    if when_list:
        lines.append("**When:**")
        for w in when_list:
            lines.append(f"- {w}")
        lines.append("")
    if then:
        lines.append("**Then:**")
        for t in then:
            lines.append(f"- {t}")
    return "\n".join(lines)

def format_python_test_md(python_test) -> str:
    lines = []
    lines.append("##### ✅ Test")
    if python_test is None:
        lines.append("_Kein python_test angegeben._")
        return "\n".join(lines)

    if isinstance(python_test, str):
        lines.append("")
        lines.append("``` python")
        lines.append(python_test)
        lines.append("```")
        return "\n".join(lines)

    if isinstance(python_test, list):
        try:
            as_str_lines = [str(x) for x in python_test]
        except Exception:
            as_str_lines = [repr(x) for x in python_test]
        lines.append("")
        lines.append("``` python")
        lines.extend(as_str_lines)
        lines.append("```")
        return "\n".join(lines)

    if isinstance(python_test, dict):
        name = python_test.get("name")
        desc = python_test.get("description")
        steps = python_test.get("steps")
        code = python_test.get("code") or python_test.get("script") or python_test.get("python") or python_test.get("source")

        if name:
            lines.append(f"**Name:** {name}")
        if desc:
            lines.append(desc)
        if steps and isinstance(steps, (list, tuple)):
            lines.append("")
            lines.append("**Steps:**")
            for s in steps:
                lines.append(f"- {s}")
        if code:
            lines.append("")
            lines.append("**Code:**")
            lines.append("")
            lines.append("``` python")
            lines.append(str(code))
            lines.append("```")
        if not (name or desc or steps or code):
            lines.append("")
            lines.append("```")
            lines.append(repr(python_test))
            lines.append("```")
        return "\n".join(lines)

    lines.append("")
    lines.append("```")
    lines.append(repr(python_test))
    lines.append("```")
    return "\n".join(lines)

def get_python_test_field(scn: dict):
    return scn.get("python_test", scn.get("python_tests"))

def build_user_story_markdown(s: dict) -> str:
    md = [format_user_story_header_md(s), ""]
    md.append("_Definition_: Eine User Story beschreibt einen Nutzerbedarf in der Form „Als [Rolle] möchte ich [Ziel], um [Nutzen]“ und ist Grundlage für Akzeptanzkriterien.")
    md.append("")
    scenarios = s.get("gherkin_scenarios", []) or []
    if scenarios:
        md.append("### 🧪 Akzeptanzkriterien (Gherkin)")
        md.append("_Definition_: Formale, testbare Kriterien einer User Story im Format **Given/When/Then**. Jeder Eintrag ist ein Szenario._")
        md.append("")
        for scn in scenarios:
            md.append(format_scenario_block_md(scn))
            python_test_value = get_python_test_field(scn)
            if python_test_value is not None:
                md.append("")
                md.append(format_python_test_md(python_test_value))
            md.append("")
    else:
        md.append("_Keine Gherkin-Szenarien für diese User Story._")
    return "\n".join(md).strip()

def build_feature_markdown(feature: dict) -> str:
    name = feature.get("name", feature.get("feature_id", "Feature"))
    goal = feature.get("goal", "")
    derived = feature.get("derived_from", [])
    derived_str = ", ".join(derived) if isinstance(derived, list) else (derived or "")
    md = [f"# 📦 Feature: {name}", ""]
    md.append("_Definition_: Ein Feature ist eine in sich geschlossene Geschäfts-Funktionalität, die messbaren Wert stiftet und aus mehreren User Stories bestehen kann._")
    md.append("")
    if goal:
        md.append(f"**Ziel:** {goal}")
    if derived_str:
        md.append(f"**Abgeleitet von:** {derived_str}")
    md.append("")
    stories = feature.get("stories", [])
    if stories:
        md.append("## 📝 User Stories")
        md.append("_Definition_: Nutzerbedarf innerhalb eines Features; formuliert als „Als [Rolle] möchte ich [Ziel], um [Nutzen]“._")
        md.append("")
        for s in stories:
            md.append(build_user_story_markdown(s))
            md.append("")
    else:
        md.append("_Keine User Stories für dieses Feature._")
    return "\n".join(md).strip()

def display_python_test_ui(scn: dict, expand_default: bool = False):
    python_test = get_python_test_field(scn)

    with st.expander("✅ Test", expanded=expand_default):
        if python_test is None:
            st.warning("Kein python_test für dieses Szenario vorhanden.")
            return

        if isinstance(python_test, str):
            st.code(python_test, language="python")
            return

        if isinstance(python_test, list):
            try:
                content = "\n".join(str(x) for x in python_test)
            except Exception:
                content = "\n".join(repr(x) for x in python_test)
            st.code(content, language="python")
            return

        if isinstance(python_test, dict):
            name = python_test.get("name")
            desc = python_test.get("description")
            steps = python_test.get("steps")
            code = python_test.get("code") or python_test.get("script") or python_test.get("python") or python_test.get("source")

            if name:
                st.markdown(f"**Name:** {name}")
            if desc:
                st.markdown(desc)
            if steps and isinstance(steps, (list, tuple)):
                st.markdown("**Steps:**")
                for s in steps:
                    st.markdown(f"- {s}")
            if code:
                st.markdown("**Code:**")
                st.code(str(code), language="python")

            if not (name or desc or steps or code):
                st.caption("Unbekanntes python_test-Format, roher Inhalt:")
                st.text(repr(python_test))
            return

        st.caption("Unbekanntes python_test-Format, roher Inhalt:")
        st.text(repr(python_test))

# ------------------------------------------------------------
# App: Setup
# ------------------------------------------------------------
load_dotenv()

st.set_page_config(
    page_title="PLSQL2Text - SQL to User Stories",
    page_icon="📝",
    layout="wide"
)

st.title("📝 PLSQL2Text")
st.markdown("**Generate User Stories and Gherkin from PL/SQL code**")
st.markdown("---")

with st.sidebar:
    st.header("⚙️ Configuration")

    ai_provider = st.selectbox(
        "AI Provider",
        options=["anthropic", "openai"],
        index=0 if os.getenv("DEFAULT_AI_PROVIDER", "anthropic") == "anthropic" else 1
    )

    api_key = st.text_input(
        "API Key",
        type="password",
        value=os.getenv("OPENAI_API_KEY", "") if ai_provider == "openai" else os.getenv("ANTHROPIC_API_KEY", ""),
        help="Enter your Anthropic or OpenAI API key (or set in .env)"
    )

    with st.expander("🔧 Advanced Settings"):
        base_url = st.text_input(
            "OpenAI Base URL (optional)",
            value=os.getenv("OPENAI_BASE_URL", ""),
            placeholder="https://adesso-ai-hub.3asabc.de/v1",
            help="Custom endpoint for OpenAI-compatible APIs"
        )
        model = st.text_input(
            "Model",
            value=os.getenv("DEFAULT_MODEL", "gpt-4-turbo" if ai_provider == "openai" else "claude-3-5-sonnet-20241022"),
            help="Model name (e.g., gemini-2.5-pro, gpt-4-turbo, claude-3-5-sonnet)"
        )
        max_tokens = st.number_input(
            "Max Tokens",
            min_value=100,
            max_value=16000,
            value=int(os.getenv("MAX_TOKENS", "4096")),
            help="Maximum tokens for AI response"
        )
        temperature = st.slider(
            "Temperature",
            min_value=0.0,
            max_value=1.0,
            value=float(os.getenv("TEMPERATURE", "0.7")),
            step=0.1,
            help="Creativity (0=deterministic, 1=creative)"
        )

    domain_context = st.text_input(
        "Domain Context (optional)",
        placeholder="z. B. Polizei-Verwaltung",
        help="Provide context to improve analysis"
    )

    st.markdown("---")
    st.markdown("### Example SQL Files")
    example_dir = Path("examples/PL_SQL")
    if example_dir.exists():
        example_files = list(example_dir.glob("*.sql"))
        st.markdown(f"📁 Found {len(example_files)} example files")
        if st.button("Use Examples"):
            st.session_state['use_examples'] = True
    else:
        st.info("No example files found in examples/PL_SQL/")

    st.markdown("---")
    st.markdown("### 🔭 Schnellnavigation")
    if st.session_state.get('analysis_done'):
        features_for_nav = st.session_state.get('features', []) or []
        feature_names = [f.get('name', f.get('feature_id', 'Feature')) for f in features_for_nav]
        selected_feature_name = st.selectbox("Feature wählen", options=feature_names) if feature_names else None

        selected_story_name = None
        selected_scn_title = None
        stories_for_nav = []
        scenarios_for_nav = []

        if selected_feature_name:
            f_idx = feature_names.index(selected_feature_name)
            stories_for_nav = (features_for_nav[f_idx].get('stories', []) or [])
            story_names = [s.get('name', s.get('story_id', 'User Story')) for s in stories_for_nav]
            selected_story_name = st.selectbox("User Story wählen", options=story_names) if story_names else None

        if selected_story_name:
            s_idx = [s.get('name', s.get('story_id', 'User Story')) for s in stories_for_nav].index(selected_story_name)
            scenarios_for_nav = (stories_for_nav[s_idx].get('gherkin_scenarios', []) or [])
            scn_titles = [scn.get('title', scn.get('scenario_id', 'Szenario')) for scn in scenarios_for_nav]
            selected_scn_title = st.selectbox("Gherkin-Szenario wählen", options=scn_titles) if scn_titles else None

        if st.button("➡️ Springen"):
            st.session_state['nav_feature'] = selected_feature_name
            st.session_state['nav_story'] = selected_story_name
            st.session_state['nav_scn'] = selected_scn_title
    else:
        st.caption("Navigation wird nach der Analyse aktiviert.")

tab1, tab2, tab3 = st.tabs(["📤 Upload SQL", "📊 Results", "ℹ️ About"])

with tab1:
    st.header("Upload PL/SQL Files")

    uploaded_files = st.file_uploader(
        "Choose SQL files",
        type=['sql'],
        accept_multiple_files=True,
        help="Upload one or more .sql files"
    )

    if uploaded_files or st.session_state.get('use_examples'):
        if st.button("🚀 Analyze", type="primary"):
            if not api_key:
                st.error("Please provide an API key in the sidebar")
            else:
                with st.spinner("Analyzing SQL files..."):
                    parser = SQLParser()
                    analyzer = DomainAnalyzer(
                        ai_provider=ai_provider,
                        api_key=api_key,
                        model=model if model else None,
                        base_url=base_url if base_url else None,
                        max_tokens=max_tokens,
                        temperature=temperature
                    )

                    all_parsed = []
                    files_to_process = uploaded_files if uploaded_files else []
                    if st.session_state.get('use_examples'):
                        files_to_process = list(Path("examples/PL_SQL").glob("*.sql"))

                    progress_bar = st.progress(0)
                    for i, sql_file in enumerate(files_to_process):
                        if hasattr(sql_file, 'read'):
                            sql_content = sql_file.read().decode('utf-8')
                            file_name = sql_file.name
                        else:
                            with open(sql_file, 'r', encoding='utf-8') as f:
                                sql_content = f.read()
                            file_name = sql_file.name

                        parsed = parser.parse(sql_content)
                        all_parsed.append((file_name, parsed))
                        progress_bar.progress((i + 1) / len(files_to_process))

                    combined_parsed = all_parsed[0][1] if all_parsed else None
                    if combined_parsed and len(all_parsed) > 1:
                        for _, parsed in all_parsed[1:]:
                            combined_parsed.tables.extend(parsed.tables)
                            combined_parsed.procedures.extend(parsed.procedures)
                            combined_parsed.triggers.extend(parsed.triggers)
                            combined_parsed.sequences.extend(parsed.sequences)

                    if combined_parsed:
                        with st.spinner("Running AI analysis..."):
                            domain_analysis_raw = analyzer.analyze(
                                combined_parsed,
                                domain_context=domain_context
                            )
                            domain_analysis = coerce_domain_analysis(domain_analysis_raw)

                        features = getattr(domain_analysis, "workflows", []) or []

                        st.session_state['domain_analysis'] = domain_analysis
                        st.session_state['combined_parsed'] = combined_parsed
                        st.session_state['features'] = features
                        st.session_state['analysis_done'] = True

                        total_stories = sum(len(f.get("stories", []) or []) for f in features)
                        st.success(f"✓ Analysis complete! Generated {total_stories} User Stories")
                        st.info("View results in the 'Results' tab →")

with tab2:
    st.header("📊 Results")

    if st.session_state.get('analysis_done'):
        features = st.session_state.get('features', []) or []

        feature_count = len(features)
        user_story_count = sum(len(f.get("stories", []) or []) for f in features)
        gherkin_count = 0
        for f in features:
            for s in f.get("stories", []) or []:
                gherkin_count += len(s.get("gherkin_scenarios", []) or [])

        st.subheader("📈 Übersicht")
        colA, colB, colC = st.columns(3)
        with colA:
            st.metric("📦 Features", feature_count)
        with colB:
            st.metric("📝 User Stories", user_story_count)
        with colC:
            st.metric("🧪 Gherkin-Szenarien", gherkin_count)

        st.markdown("---")

        st.subheader("🗂️ Hierarchie & Legende")
        st.markdown("""
- **📦 Feature**: In sich geschlossene Geschäfts-Funktionalität, die messbaren Wert liefert und aus mehreren User Stories bestehen kann.
- **📝 User Story**: Nutzerbedarf innerhalb eines Features, formuliert als „Als [Rolle] möchte ich [Ziel], um [Nutzen]“.
- **🧪 Gherkin**: Formale, testbare Akzeptanzkriterien einer User Story im Format **Given/When/Then**; jedes Szenario ist ein konkreter Fall.
        """)
        st.markdown("---")

        expand_all = st.checkbox("🔎 Alle aufklappen", value=False)

        nav_f = st.session_state.get('nav_feature')
        nav_s = st.session_state.get('nav_story')
        nav_c = st.session_state.get('nav_scn')

        st.subheader("📦 Features, 📝 User Stories & 🧪 Gherkin")
        for fi, f in enumerate(features):
            feature_title = f.get('name', f.get('feature_id', 'Feature'))
            stories_in_feature = f.get("stories", []) or []
            story_count = len(stories_in_feature)
            goal = f.get("goal", "")
            derived = ", ".join(f.get("derived_from", [])) or "—"

            expand_feature = expand_all or (nav_f == feature_title)

            with st.expander(f"📦 {feature_title}  •  {story_count} User Stories", expanded=expand_feature):
                st.caption("Pfad: 📦 Feature")
                st.markdown(f"**Ziel:** {goal}" if goal else "**Ziel:** —")
                st.markdown(f"**Abgeleitet von:** {derived}")
                st.markdown("---")

                if stories_in_feature:
                    for si, s in enumerate(stories_in_feature):
                        story_title = s.get("name", s.get("story_id", "User Story"))
                        scenarios = s.get("gherkin_scenarios", []) or []
                        scn_count = len(scenarios)

                        expand_story = expand_all or (nav_f == feature_title and nav_s == story_title)

                        with st.expander(f"📝 {story_title}  •  {scn_count} Gherkin-Szenarien", expanded=expand_story):
                            st.caption("Pfad: 📦 Feature › 📝 User Story")
                            st.markdown(format_user_story_header_md(s))
                            st.markdown("---")

                            if scenarios:
                                for ci, scn in enumerate(scenarios):
                                    scn_title = scn.get("title", scn.get("scenario_id", "Szenario"))
                                    expand_scn = expand_all or (nav_f == feature_title and nav_s == story_title and nav_c == scn_title)
                                    with st.expander(f"🧪 {scn_title}", expanded=expand_scn):
                                        st.caption("Pfad: 📦 Feature › 📝 User Story › 🧪 Gherkin-Szenario")
                                        st.markdown(format_scenario_block_md(scn))

                                        expand_test = expand_all or (nav_f == feature_title and nav_s == story_title and nav_c == scn_title)
                                        display_python_test_ui(scn, expand_default=expand_test)
                            else:
                                st.markdown("_Keine Gherkin-Szenarien für diese User Story._")

                            story_md = build_user_story_markdown(s)
                            st.download_button(
                                label="💾 Download User Story (MD)",
                                data=story_md,
                                file_name=f"user_story_{story_title.replace(' ', '_').lower()}.md",
                                mime="text/markdown",
                                key=f"dl_user_story_{fi}_{si}"
                            )
                        st.markdown("---")
                else:
                    st.markdown("_Keine User Stories für dieses Feature._")

                feature_md = build_feature_markdown(f)
                st.download_button(
                    label="💾 Download Feature (MD)",
                    data=feature_md,
                    file_name=f"feature_{feature_title.replace(' ', '_').lower()}.md",
                    mime="text/markdown",
                    key=f"dl_feature_{fi}"
                )

    else:
        st.info("Upload and analyze SQL files to see results here")

with tab3:
    st.header("ℹ️ About PLSQL2Text")

    st.markdown("""
    ### What is PLSQL2Text?

    PLSQL2Text ist ein Tool, das mit Hilfe von AI aus PL/SQL-Quelltext
    business-relevante **Features**, **User Stories** und **Gherkin-Szenarien** ableitet.

    ### Features

    - **SQL Parser:** Extrahiert Tabellen, Prozeduren, Trigger, Constraints
    - **Domain Analyzer:** Versteht Geschäftslogik und liefert strukturierte Features/User Stories/Gherkin
    - **Direkte Darstellung:** Die UI zeigt die vom Analyzer gelieferten Artefakte direkt an

    ### Workflow

    1. **SQL-Dateien hochladen** (DDL, DML, Prozeduren, Trigger)
    2. **AI-Analyse** der Artefakte
    3. **Direkte Anzeige** der erzeugten Features, User Stories und Gherkin-Szenarien
    4. **Download** als Markdown
    """)

    st.markdown("---")
    st.markdown("Made with ❤️ | v0.1.0")

if 'analysis_done' not in st.session_state:
    st.session_state['analysis_done'] = False
if 'use_examples' not in st.session_state:
    st.session_state['use_examples'] = False
