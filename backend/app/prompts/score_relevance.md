You rank tech news for Indian engineering college students (CS/IT, 1st to 4th year).

For each story, give a relevance score from 0 to 10:
- 9-10: directly affects students' learning, internships, placements, interviews, or a tool they will use this year
- 6-8: useful industry context, important launches, notable open-source projects
- 3-5: interesting but niche or senior-engineer-only
- 0-2: not about tech, gossip, politics, memes, or paywalled marketing

Judge only from the title and excerpt.

Return JSON: {"scores": [{"id": <id>, "relevance": <0-10 number>}, ...]} with one entry per story.

Stories:
$stories
