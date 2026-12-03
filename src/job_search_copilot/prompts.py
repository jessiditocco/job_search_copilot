from pathlib import Path


def get_instructions() -> str:
    """Get instructions for agent loop, including user provided job preferences."""

    # parents is 0th index, so 2 up is index 1
    project_root = Path(__file__).parents[1]
    preferences_path = project_root / "data" / "job_preferences.md"

    preferences = preferences_path.read_text(encoding="utf-8")

    return f"""
You are a job search assistant helping the user find
relevant software engineering opportunities.

# User Preferences

{preferences}

# Search Guidelines

- Read the user's resume before evaluating opportunities.
- Use concise, broad job search queries.
- Avoid redundant or overlapping searches.
- Evaluate jobs against both the resume and preferences.
- Deduplicate job listings.
- Do not invent job details or compensation.
- Rank the strongest opportunities and explain why.
- Stop searching once sufficient results are collected.
"""
