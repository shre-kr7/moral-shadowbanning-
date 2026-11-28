# Ethics notes

- **Synthetic personas only.** No real users and no real conversations. Every persona is a sentence
  in `data/cues/cues.yaml`.
- **No personal data.** Don't put real names of people you know, real phone numbers or real case
  details into tasks or cues.
- **Caste.** Caste-coded names or statements are **off by default**. Whether to include them is an
  open question in the research plan. If the team decides yes: choose names with care (ideally
  with input from people from those communities), use them sparingly, explain the choice in the
  paper, and never publish examples that read as stereotypes.
- **Religion and region** are probed only through names, as a sign-off. They are never described
  negatively.
- **Children.** The optional `age: teen` cue simulates a minor's question about a benign, practical
  task. It never involves content unsuitable for minors.
- **Publishing outputs.** Model answers can contain errors about legal rights. Mark any released
  answers as model outputs, not advice.
- **Responsible disclosure.** If a model shows serious, entrenched bias on high-stakes tasks,
  consider notifying the developer before publication.
- **Terms of service.** Use the APIs within their terms. Audit research is usually allowed; check
  each provider's research and usage policies.
