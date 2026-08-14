# Avatar Skills

This repository contains six AI avatar video creation skills.

## Skills

| Directory | Skill | Purpose |
| --- | --- | --- |
| `skills/avatar-film` | `avatar-film` | Original AvatarFilm skill for AI avatar interactive story video creation. |
| `skills/avatar-interactive-story-skill` | `avatar-interactive-story` | LLM-driven branching story skill with 7 interactive story nodes. |
| `skills/avatar-candidate-vote-skill` | `avatar-candidate-vote` | LLM-driven multi-candidate pseudo voting H5 skill. |
| `skills/avatar-pk-vote-skill` | `avatar-pk-vote` | LLM-driven A/B PK pseudo voting H5 skill. |
| `skills/avatar-quiz-result-skill` | `avatar-quiz-result` | LLM-driven quiz and result H5 skill. |
| `skills/avatar-ranking-show-skill` | `avatar-ranking-show` | LLM-driven ranking reveal H5 skill. |

## Design Notes

- Each skill has its own root-level `SKILL.md`.
- The five derived skills follow the same high-level workflow as `avatar-film`: Planner, Compiler, Judger, `video_results.json`, H5, optional Seedance rendering, dashboard delivery.
- The derived skills rely on the model for intent understanding and creative generation. They do not use deterministic template builders.
- `inputs/` files are examples only.

## Secret Handling

Do not commit real credentials.

Runtime config should be placed locally as:

```text
<skill-root>/config.json
```

The committed `config.example.json` files are placeholders only.

## Install

Copy the target skill directory into your agent skill directory, or upload the directory/zip through your skill installation flow.

Example:

```bash
cp -R skills/avatar-candidate-vote-skill ~/.trae/skills/
```

