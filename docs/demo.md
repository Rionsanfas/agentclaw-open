# Sample report · Shared inboxes

Three fictional buyer questions from the [offline demo](../examples/demo.json). Each column counts answers.

| Brand | Absent | Mentioned | Shortlisted | Recommended | Discouraged |
| --- | ---: | ---: | ---: | ---: | ---: |
| MarbleRelay | 0 | 0 | 1 | 1 | 1 |
| Torren Desk | 1 | 1 | 1 | 0 | 0 |
| Canvasfin | 1 | 0 | 0 | 1 | 1 |

## Which help desk fits two agents who only use email?

> I recommend MarbleRelay for your team. Torren Desk also offers phone support.

| Brand | Decision | Evidence |
| --- | --- | --- |
| MarbleRelay | Recommended | I recommend MarbleRelay for your team. |
| Torren Desk | Mentioned | Torren Desk also offers phone support. |
| Canvasfin | Absent | — |

Fictional source · `https://marblerelay.example/features`

## Which inboxes should we evaluate for multilingual support?

> Compare MarbleRelay and Torren Desk for language coverage. Skip Canvasfin for this workflow.

| Brand | Decision | Evidence |
| --- | --- | --- |
| MarbleRelay | Shortlisted | Compare MarbleRelay and Torren Desk for language coverage. |
| Torren Desk | Shortlisted | Compare MarbleRelay and Torren Desk for language coverage. |
| Canvasfin | Discouraged | Skip Canvasfin for this workflow. |

## What would you pick for a self-hosted inbox?

> Avoid MarbleRelay for self-hosting. My first choice is Canvasfin.

| Brand | Decision | Evidence |
| --- | --- | --- |
| MarbleRelay | Discouraged | Avoid MarbleRelay for self-hosting. |
| Torren Desk | Absent | — |
| Canvasfin | Recommended | My first choice is Canvasfin. |

Fictional source · `https://marblerelay.example/hosting`

[Run the demo locally](../README.md#quick-start) · [Review the labels](../RUBRIC.md)
