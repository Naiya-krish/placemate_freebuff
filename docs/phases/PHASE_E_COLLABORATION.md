# Phase E — Peer and Mentor Collaboration

> **State:** ⚪ **Not started (0/2 slices)**
> **Purpose:** rehearsal without an AI, and a human who can actually check the AI's work.
> **Priority:** P7 — the last phase, because the individual preparation loop must be strong first.

---

## 1. What already exists (don't rebuild it)

| Building block | Where | State |
| --- | --- | --- |
| Peer rounds (question cards + structured feedback) | `services/mentors.py`, `models/human.py` | ✅ class 1 — works |
| `counts_toward_readiness=False` enforcement | same | ✅ tested |
| Mentor console: onboarding, conduct, calibration, conflicts, queue | `frontend/src/app/mentor`, `routes/reviews.py` | ✅ class 1 |
| **Blind** human scoring (separate fields) | `models/human.py`, `test_human_review_blind.py` | ✅ tested |
| Role gate `mentor` / `faculty` | `api/deps.py::require_roles` | ✅ |
| Live session slots | `LIVE_SESSIONS_ENABLED` | ✅ booking exists |

**The governance is already right.** That is unusual and worth stating: peer scores already cannot
feed readiness, and mentors already score blind. Phase E adds *experience*, not safety.

---

## 2. E1 — Richer peer practice — ⚪

> **Priority:** P7 · **Status:** class 1 (cards) → needs improvement · **Deps:** B4 · **Complexity:** M

### 2.1 The gap

Today peers exchange question cards plus structured feedback — **not** a spoken exchange. That was a
deliberate Phase 2 scope decision, not an oversight. It works, but it is a rehearsal tool rather than a
mock interview.

### 2.2 Scope

| Layer | Change |
| --- | --- |
| **Frontend** | optional spoken/simulated-peer room, reusing the interview room components; a richer peer feedback transcript |
| **Backend** | peer session state; peer feedback stored with its own source tag |
| **Security/fairness** | **peer scores never feed readiness or college analytics** — already enforced, must remain so |

### 2.3 Acceptance

- [ ] A peer session can run end to end and be reviewed afterwards
- [ ] Peer feedback is clearly attributed and visibly separate from AI and mentor scores
- [ ] **A peer session still changes no readiness value** (asserted)

### 2.4 Tests

Peer-session lifecycle · readiness-invariance for peer sessions · transcript privacy (a peer sees only
what they are entitled to).

---

## 3. E2 — Live mentor sessions — ⚪

> **Priority:** P7 · **Status:** class 1 (booking) → needs verification · **Deps:** D2 · **Complexity:** M

### 3.1 Scope

| Layer | Change |
| --- | --- |
| **Frontend** | slot selection, session detail, post-session blind review entry |
| **Backend** | slot lifecycle, cancellation, no-show handling, review linkage |
| **Security/privacy** | **no recording by default**; no PII in logs; a session is not visible to an officer |

### 3.2 Acceptance

- [ ] A student books, attends and receives a blind mentor review
- [ ] The mentor still cannot see the AI score before submitting
- [ ] Cancellation and expiry are handled without orphaned queue items

### 3.3 Tests

Slot lifecycle · blind review after a live session · cancellation / expiry · authz (a student cannot
read another student's session).

---

## 4. Phase E scoreboard

| Slice | State | Class before → after | Deps |
| --- | --- | --- | --- |
| E1 Peer practice | ⚪ | 1 → — | B4 |
| E2 Live sessions | ⚪ | 1 → — | D2 |

**Phase E is 0% complete (0 of 2).**

---

## 5. Recommended order inside this phase

1. **E2** — booking already exists; closing the loop to a blind review is smaller than it looks.
2. **E1** — the spoken peer room is the larger piece and depends on B4 for per-answer feedback.

---

## 6. What this phase must never do

| Do not | Because |
| --- | --- |
| Let a peer score influence readiness | `AGENTS.md` §7 — peer scores are rehearsal only |
| Reveal the AI score to a mentor before they submit | Blindness is the point; it is what makes the human check meaningful |
| Record a live session by default | Privacy; consent must be explicit |
| Show a mentor session to an officer | Officers see aggregates only |
