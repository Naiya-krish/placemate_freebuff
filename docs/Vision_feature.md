## 15. PlaceMate Product Vision and Feature Requirements

PlaceMate is a complete AI-powered campus placement preparation ecosystem.

The primary objective is to make students genuinely prepared for real placement interviews, not simply help them memorize answers.

### Product priorities

P0 — Preserve existing functionality, security, correctness, and reliability.

P1 — Advanced technical and project-based interview experience.

P2 — Coding, DSA, and core computer science preparation.

P3 — Aptitude, reasoning, and placement assessments.

P4 — HR and behavioral interviews.

P5 — Company-specific and job-description-based preparation.

P6 — Complete placement simulation.

P7 — Peer interviews, mentor interviews, and collaborative preparation.

P8 — Personalized learning roadmaps and advanced analytics.

### Technical interview experience

This is the signature feature of PlaceMate.

The interviewer must evaluate genuine understanding through:

- Conceptual questions.
- Project architecture discussions.
- Technology selection and trade-offs.
- Database and API design.
- Authentication and security.
- Debugging and troubleshooting.
- Performance and scalability.
- Real-world engineering scenarios.
- System design fundamentals.
- Practical implementation questions.

The interviewer must ask adaptive follow-up questions and investigate unsupported claims.

Questions must be grounded in reviewed question-bank content and verified resume/project evidence. Any AI-generated scenario must be factually validated or clearly identified as a hypothetical scenario.

The system must evaluate technical accuracy, conceptual understanding, practical reasoning, problem-solving, and communication using the visible versioned rubric.

### Project understanding

Students must be able to explain every important project they present in their resumes.

Evaluate:

- Problem statement.
- Architecture.
- Technology stack.
- Frontend and backend.
- Database design.
- APIs and data flow.
- Security.
- Error handling.
- Deployment.
- Testing.
- Performance.
- Limitations.
- Trade-offs.
- Future improvements.

Never assume project ownership from resume text alone.

### Complete preparation ecosystem

Plan and implement the following capabilities through independently testable slices:

1. Resume and career preparation.
2. Aptitude and logical reasoning.
3. Coding and DSA practice.
4. Core CS fundamentals.
5. Technical learning resources.
6. AI technical interviews.
7. Project-based interviews.
8. System design interviews.
9. HR and behavioral interviews.
10. Company and job-specific preparation.
11. Complete placement simulation.
12. Peer and mentor interviews.
13. Personalized preparation roadmaps.
14. Student performance analytics.
15. Placement officer analytics and content administration.

### Frontend experience

Extend existing routes and components rather than rebuilding the frontend.

Organize student experiences into:

- Overview and placement readiness.
- Learning and preparation.
- Aptitude.
- Coding and DSA.
- Technical subjects.
- Interview Center.
- Project interviews.
- HR interviews.
- Complete placement simulation.
- Resume Studio.
- Company preparation.
- Learning roadmap.
- Performance and history.
- Profile and privacy settings.

Extend officer and admin navigation only where necessary.

Every new page must connect to a real implemented workflow or clearly display its disabled state.

### Product acceptance criteria

- Students can follow a coherent preparation journey.
- Technical interviews test depth rather than keyword recognition.
- Project interviews investigate actual implementation decisions.
- Coding execution is isolated from the API server.
- Assessments are securely timed and submitted.
- Feedback is grounded in actual responses.
- Human, AI, and peer scores remain separated according to existing fairness rules.
- The current PlaceMate visual identity remains unchanged.
- Every feature is implemented behind the appropriate flag and tested before activation.

### Execution rule

This section defines the long-term product direction, not permission to implement every feature immediately.

Follow the existing one-slice-at-a-time workflow.

Implement only the feature requested in the current development task. Record additional opportunities in docs/BACKLOG.md.

The existing architecture, security rules, privacy rules, testing standards, and stop rules always take precedence.