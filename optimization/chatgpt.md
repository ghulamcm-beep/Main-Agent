Yes. Since your system now includes:

* company info
* job description
* candidate CV
* full interview conversation
* final evaluation
* final summary

we must design **how and when each is used WITHOUT slowing the real-time conversation**.

The key principle is:

> Use company info, JD, and CV as **static context loaded once**, and use conversation dynamically.
> NOT sending everything to Gemini on every message.

Below is the **correct production design** optimized for speed and correctness.

---

# 1. What the system receives as input

Your agent has 4 input sources total:

```
1. Company Info        (static)
2. Job Description     (static)
3. Candidate CV        (static)
4. Candidate messages  (dynamic, from MongoDB Change Stream)
```

---

# 2. When each input is used (CRITICAL for performance)

| Input                | Loaded when     | Used when                 | Frequency     |
| -------------------- | --------------- | ------------------------- | ------------- |
| Company info         | agent startup   | conversation + evaluation | once          |
| Job description      | agent startup   | conversation + evaluation | once          |
| Candidate CV         | interview start | conversation + evaluation | once          |
| Candidate messages   | realtime        | conversation              | every message |
| Conversation history | realtime        | evaluation + summary      | end           |

---

# 3. Correct architecture with summary and evaluation

```
                START INTERVIEW
                       │
                       ▼
          Load Company Info, JD, CV into memory
                       │
                       ▼
                Conversation Loop
                       │
MongoDB Change Stream → Agent → Gemini → MongoDB → TTS
                       │
                       ▼
                END INTERVIEW EVENT
                       │
                       ▼
                Evaluation Engine
                       │
                       ▼
          Gemini generates structured result
                       │
                       ▼
                 Save evaluation
```

---

# 4. Where each data is stored

## MongoDB collection: interview_context

Stored ONCE per interview.

```
{
  interview_id: "uuid",

  company_info: "...",

  job_description: "...",

  candidate_cv: "...",

  created_at: ISODate
}
```

Agent loads this once into memory.

---

## MongoDB collection: conversation

```
{
  interview_id: "uuid",

  speaker: "candidate" | "agent",

  text: "...",

  timestamp: ISODate,

  sequence: Number
}
```

Realtime conversation only.

---

## MongoDB collection: evaluation

```
{
  interview_id: "uuid",

  scores: {
    technical: 8,
    communication: 7,
    problem_solving: 6,
    confidence: 7,
    overall: 7
  },

  decision: "selected",

  strengths: "...",

  weaknesses: "...",

  summary: "...",

  recommendation: "...",

  created_at: ISODate
}
```

Created once at end.

---

# 5. Memory structure inside agent (critical for speed)

Agent loads everything into RAM:

```
agent_state = {

 interview_id: {

   company_info: "...",

   job_description: "...",

   candidate_cv: "...",

   conversation_history: []
 }
}
```

This avoids DB reads during conversation.

---

# 6. Conversation prompt structure (FAST version)

Do NOT send full CV and JD every time.

Instead use compressed context.

Example real prompt sent to Gemini:

```
System:
You are a professional interviewer.

Job:
Backend Python Developer

Candidate background:
3 years Python, FastAPI, MongoDB

Candidate said:
"I used multithreading in my project"

Reply as interviewer.
```

This is fast and sufficient.

---

# 7. Summary generation (runs AFTER interview ends)

Summary is generated once.

NOT during realtime conversation.

Gemini receives full data:

```
Company info
Job description
Candidate CV
Full conversation history
```

Gemini returns structured output.

---

# 8. Final evaluation prompt example

```
You are an expert interviewer.

Company info:
...

Job description:
...

Candidate CV:
...

Interview conversation:
...

Return JSON:

{
 score_technical: 0-10,
 score_communication: 0-10,
 score_confidence: 0-10,
 overall_score: 0-10,
 decision: "selected or rejected",
 strengths: "...",
 weaknesses: "...",
 summary: "...",
 recommendation: "..."
}
```

---

# 9. Summary vs Evaluation difference

Summary = what happened in interview
Evaluation = judgment + scoring

Example summary:

```
Candidate has strong Python and backend knowledge.
Answered threading and database questions well.
Struggled slightly in system design.
Communication was clear and confident.
```

---

# 10. When summary is generated

Triggered by:

```
interview_status = "completed"
```

Agent detects and runs evaluator.

---

# 11. Full lifecycle timeline

```
Interview start
    ↓
Load company info, JD, CV into memory

Conversation phase:
    MongoDB → Agent → Gemini → MongoDB → TTS

Interview end
    ↓
Agent fetches full conversation
    ↓
Gemini generates:
   scores
   decision
   summary
   strengths
   weaknesses
    ↓
Stored in MongoDB evaluation collection
```

---

# 12. Latency impact (important)

Realtime conversation speed is NOT affected because:

Company info, JD, CV are loaded once.

Summary and evaluation happen AFTER interview.

Realtime latency remains:

300–500 ms

---

# 13. Correct architecture diagram (final)

```
                    MongoDB
             (conversation collection)
                     │
                     ▼
              Change Stream
                     │
                     ▼
                   Agent
          ┌──────────┼──────────┐
          │          │          │
          ▼          ▼          ▼
   Memory Context   Gemini    Evaluator
 (Company, JD, CV) Engine      Engine
          │                     │
          ▼                     ▼
      Response              Summary +
      to MongoDB           Evaluation
          │                     │
          ▼                     ▼
         TTS                MongoDB
```

---

# 14. What Gemini receives during realtime conversation

Gemini receives ONLY:

```
System prompt
Compressed job info
Compressed CV info
Recent conversation
Latest candidate message
```

NOT full raw data.

This keeps it fast.

---

# 15. What Gemini receives during evaluation

Gemini receives FULL:

```
Company info
Job description
Candidate CV
Full conversation
```

Speed not critical here.

Accuracy is priority.

---

# 16. Recommended Gemini models usage

Realtime conversation:

Use
gemini-1.5-flash

Evaluation and summary:

Use
gemini-1.5-pro (better reasoning)

---

# 17. Final system responsibilities of agent

Agent does:

Realtime:

* listen MongoDB
* generate interviewer replies
* send replies to MongoDB

Post interview:

* evaluate candidate
* generate summary
* generate decision
* store evaluation

---

# 18. Final input/output definition

Input:

```
Company info
Job description
Candidate CV
Candidate speech text (MongoDB)
```

Output:

```
Agent reply text → MongoDB → TTS

Final evaluation → MongoDB

Final summary → MongoDB
```

---

If you want, I can now give you the **exact MongoDB schema + production Python code for realtime agent + evaluator using Gemini Flash and Pro optimized for <500 ms latency.**
