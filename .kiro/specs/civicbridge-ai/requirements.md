# CivicBridge AI - Requirements Document

## Project Overview
CivicBridge AI is an end-to-end, AI-powered civic access platform that translates complex government policies into clear, actionable workflows for citizens in rural and semi-urban regions.

## User Stories

### Primary Users

#### Rural & Semi-Urban Citizens
- **As a** rural citizen with limited literacy, **I want to** hear about government schemes in my local language through voice, **so that** I can understand what benefits are available to me
- **As a** citizen with intermittent internet, **I want to** complete applications offline and sync later, **so that** connectivity issues don't prevent me from accessing services
- **As a** feature phone user, **I want to** interact through IVR calls and SMS, **so that** I can access services without a smartphone

#### Students & Youth
- **As a** student, **I want to** discover scholarships I'm eligible for, **so that** I don't miss opportunities due to lack of awareness
- **As a** youth seeking employment, **I want to** find skill programs that match my profile, **so that** I can improve my job prospects
- **As a** scholarship applicant, **I want to** understand exactly what documents I need, **so that** I can prepare my application correctly

#### Government/NGO Administrators
- **As a** program administrator, **I want to** see real-time uptake analytics, **so that** I can measure scheme effectiveness
- **As a** policy maker, **I want to** understand drop-off points in applications, **so that** I can improve program design

#### Field Agents
- **As a** field agent, **I want to** handle only complex cases that automation cannot resolve, **so that** I can focus on high-value interventions
- **As a** support agent, **I want to** access complete audit trails, **so that** I can help citizens with appeals and disputes

## Functional Requirements

### FR1: Public Systems Translator
- **FR1.1** System shall ingest government schemes, policies, and notifications from multiple sources
- **FR1.2** System shall convert content into local languages (minimum 2 languages for pilot)
- **FR1.3** System shall provide voice explanations for all content
- **FR1.4** System shall offer "Explain Like I'm 10" mode for complex policies
- **FR1.5** System shall maintain accuracy of translation while simplifying language

### FR2: Personalized Eligibility Engine
- **FR2.1** System shall ask minimal, conversational questions to determine eligibility
  - **FR2.1.1** System shall start eligibility sessions with user identification and scheme selection
  - **FR2.1.2** System shall track session state including collected answers and remaining criteria
  - **FR2.1.3** System shall ask only one question at a time based on missing required criteria
  - **FR2.1.4** System shall dynamically determine the next required question based on previous answers
  - **FR2.1.5** System shall terminate sessions early when eligibility can be determined (eligible or ineligible)
  - **FR2.1.6** System shall expire inactive sessions after 15 minutes
- **FR2.2** System shall apply rule-based logic to evaluate eligibility in real-time
  - **FR2.2.1** System shall use deterministic engine as sole authority for eligibility decisions
  - **FR2.2.2** System shall evaluate partial eligibility after each answer is collected
  - **FR2.2.3** System shall identify which criteria are satisfied and which remain unmet
  - **FR2.2.4** System shall never delegate eligibility decisions to AI components
- **FR2.3** System shall explain eligibility decisions in simple terms
  - **FR2.3.1** System shall use AI to generate natural-language questions from field names
  - **FR2.3.2** System shall use AI to generate grade-3 reading level explanations for decisions
  - **FR2.3.3** System shall sanitize all AI prompts to prevent injection attacks
- **FR2.4** System shall identify missing requirements and suggest next steps
- **FR2.5** System shall detect eligibility gaps and recommend qualification paths

### FR3: Action Engine (Execution Layer)
- **FR3.1** System shall fetch verified documents from trusted digital sources with user consent
- **FR3.2** System shall auto-fill application forms using available data
- **FR3.3** System shall submit applications via government APIs where available
- **FR3.4** System shall generate e-signed documents for manual submission when APIs unavailable
- **FR3.5** System shall provide submission confirmation with tracking ID
- **FR3.6** System shall send proactive status updates via preferred channel

### FR4: Opportunity Radar (Proactive Discovery)
- **FR4.1** System shall continuously scan for new schemes, scholarships, and programs
- **FR4.2** System shall filter opportunities by location, age, education, and language
- **FR4.3** System shall proactively notify users of relevant opportunities
- **FR4.4** System shall identify eligibility gaps and suggest improvement paths
- **FR4.5** System shall maintain user preference profiles for targeted recommendations
- **FR4.6** System shall automatically recompute eligibility when user profile changes
  - **FR4.6.1** System shall publish PROFILE_UPDATED event when profile changes
  - **FR4.6.2** System shall trigger recomputation for affected user when PROFILE_UPDATED event received
  - **FR4.6.3** System shall store recomputed results in user_opportunity_cache table
  - **FR4.6.4** System shall publish OPPORTUNITY_RECOMPUTED event after successful recomputation
- **FR4.7** System shall automatically recompute eligibility when new scheme added
  - **FR4.7.1** System shall publish SCHEME_ADDED event when new scheme created
  - **FR4.7.2** System shall trigger recomputation for all active users when SCHEME_ADDED event received
  - **FR4.7.3** System shall process recomputations asynchronously without blocking requests
- **FR4.8** System shall prioritize opportunities during crisis mode
  - **FR4.8.1** System shall listen for CRISIS_ACTIVATED event
  - **FR4.8.2** System shall recompute all users when CRISIS_ACTIVATED event received
  - **FR4.8.3** System shall mark emergency schemes with priority=true in results
  - **FR4.8.4** System shall prioritize emergency schemes in opportunity rankings
- **FR4.9** System shall provide cached opportunity results endpoint
  - **FR4.9.1** System shall expose GET /opportunities/cached endpoint
  - **FR4.9.2** System shall return last recomputed results without triggering new computation
  - **FR4.9.3** System shall separate read operations from compute operations
- **FR4.10** System shall notify users of new opportunities
  - **FR4.10.1** System shall detect when eligible_count increases after recomputation
  - **FR4.10.2** System shall detect when new near-eligible opportunities unlock
  - **FR4.10.3** System shall publish NOTIFICATION_READY event when new opportunities detected
  - **FR4.10.4** System shall include opportunity summary in notification event payload

### FR5: Offline-First, Voice-First Design
- **FR5.1** System shall support voice interaction as primary interface
- **FR5.2** System shall provide IVR call support for feature phones
- **FR5.3** System shall send SMS summaries of key information
- **FR5.4** System shall cache user progress locally
- **FR5.5** System shall sync automatically when connectivity returns
- **FR5.6** System shall gracefully degrade functionality under poor connectivity

### FR6: Voice-First Interaction Pipeline
- **FR6.1** System shall accept audio input and transcribe to text using Amazon Transcribe
  - **FR6.1.1** System shall support batch mode transcription initially
  - **FR6.1.2** System shall return transcript string with confidence scores
  - **FR6.1.3** System shall fallback to Web Speech API simulation if AWS unavailable
  - **FR6.1.4** System shall support at least English and Hindi languages
  - **FR6.1.5** System shall detect language automatically when possible
- **FR6.2** System shall detect intent and route to correct service using Bedrock
  - **FR6.2.1** System shall classify intent into categories: check_eligibility, apply, status, crisis, translate, unknown
  - **FR6.2.2** System shall return intent classification with confidence score as JSON
  - **FR6.2.3** System shall route to appropriate service based on detected intent
  - **FR6.2.4** System shall handle unknown intents with fallback responses
- **FR6.3** System shall generate responses and convert to speech using Amazon Polly
  - **FR6.3.1** System shall synthesize speech from response text
  - **FR6.3.2** System shall store MP3 audio in S3 with 24-hour lifecycle
  - **FR6.3.3** System shall return S3 pre-signed URL for audio access
  - **FR6.3.4** System shall fallback to text-only response if Polly unavailable
  - **FR6.3.5** System shall select appropriate voice model based on language
- **FR6.4** System shall return structured response with transcript, intent, response text, and audio URL
- **FR6.5** System shall integrate cleanly with existing services (eligibility, opportunity, apply, crisis)
- **FR6.6** System shall be IVR-ready for future Amazon Connect integration
  - **FR6.6.1** System shall accept audio input via API Gateway
  - **FR6.6.2** System shall return both text and audio for IVR playback
  - **FR6.6.3** System shall support synchronous request-response pattern

### FR7: Crisis & Public Alerts Mode
- **FR7.1** System shall push verified emergency alerts through all channels
- **FR7.2** System shall provide shelter locations and emergency contacts
- **FR7.3** System shall explain disaster relief eligibility criteria
- **FR7.4** System shall guide users through emergency benefit applications
- **FR7.5** System shall prioritize crisis communications over regular notifications

### FR8: Appeals & Exception Handling
- **FR8.1** System shall parse rejection reasons from government responses
- **FR8.2** System shall generate personalized appeal drafts
- **FR8.3** System shall escalate complex cases to human agents
- **FR8.4** System shall maintain complete audit trails for all interactions
- **FR8.5** System shall track appeal outcomes and success rates

## Non-Functional Requirements

### NFR1: Accessibility
- **NFR1.1** System shall support minimum 2 local languages for pilot
- **NFR1.2** System shall provide voice interface with 95% accuracy
- **NFR1.3** System shall support users with literacy levels as low as grade 3
- **NFR1.4** System shall work on feature phones through IVR

### NFR2: Performance
- **NFR2.1** Eligibility checks shall complete within 5 seconds
- **NFR2.2** Voice responses shall have latency under 2 seconds
- **NFR2.3** Application submission shall complete within single session (15 minutes max)
- **NFR2.4** System shall support 1000 concurrent users per district

### NFR3: Voice Pipeline Security
- **NFR3.1** System shall validate audio file size (maximum 5MB)
- **NFR3.2** System shall rate limit voice endpoint separately from other endpoints
- **NFR3.3** System shall store audio files temporarily with 24-hour S3 lifecycle policy
- **NFR3.4** System shall not log raw transcripts containing PII
- **NFR3.5** System shall sanitize transcripts before sending to LLM
- **NFR3.6** System shall use HTTPS for all audio file transfers
- **NFR3.7** System shall require JWT authentication for voice processing endpoint

### NFR4: Privacy & Security
- **NFR4.1** System shall implement consent-first data usage
- **NFR4.2** System shall retain minimal personal data (30 days default)
- **NFR4.3** System shall provide tamper-evident audit logs
- **NFR4.4** System shall implement role-based access control
- **NFR4.5** System shall encrypt all data in transit and at rest
- **NFR4.6** System shall tie eligibility sessions to authenticated user_id from JWT tokens
- **NFR4.7** System shall prevent logging of personally identifiable information (PII) in eligibility sessions
- **NFR4.8** System shall sanitize all AI prompts to prevent prompt injection attacks

### NFR5: Reliability
- **NFR5.1** System shall maintain 99.5% uptime during business hours
- **NFR5.2** System shall gracefully handle network interruptions
- **NFR5.3** System shall recover automatically from failures
- **NFR5.4** System shall provide offline functionality for core features

### NFR6: Scalability
- **NFR6.1** System shall scale from village to national level
- **NFR6.2** System shall support addition of new schemes without code changes
- **NFR6.3** System shall handle 10x user growth within existing infrastructure
- **NFR6.4** System shall support multiple deployment regions
- **NFR6.5** System shall process opportunity recomputations asynchronously using background tasks
- **NFR6.6** System shall not block HTTP requests during opportunity recomputation
- **NFR6.7** System shall support both SQLite and DynamoDB for opportunity cache storage

### NFR7: Explainability
- **NFR7.1** Every eligibility decision shall be explainable in simple terms
- **NFR7.2** System shall provide reasoning for all recommendations
- **NFR7.3** System shall maintain decision audit trails
- **NFR7.4** System shall allow users to understand why they were rejected
- **NFR7.5** System shall maintain audit entries for opportunity recomputations with timestamps
- **NFR7.6** System shall log OPPORTUNITY_RECOMPUTED events without exposing full user profiles

## Constraints

### Technical Constraints
- Must work on 2G networks with intermittent connectivity
- Must support feature phones through IVR/SMS
- Must integrate with existing government APIs where available
- Must handle multiple local languages and dialects

### Business Constraints
- Pilot limited to 2-3 high-impact schemes initially
- Must demonstrate ROI within 6 months
- Must comply with government data protection regulations
- Must work within existing government infrastructure

### User Constraints
- Target users have limited digital literacy
- Primary interaction must be voice-based
- Must work in low-bandwidth environments
- Must respect cultural and linguistic preferences

## Acceptance Criteria

### Voice-First Interaction Pipeline

#### Audio Transcription
- System can accept audio files up to 5MB in size
- System transcribes audio to text using Amazon Transcribe with >95% accuracy
- System returns transcript with confidence scores
- System falls back to Web Speech API simulation when AWS unavailable
- System detects language automatically (English, Hindi minimum)

#### Intent Detection and Routing
- System classifies intent into predefined categories (check_eligibility, apply, status, crisis, translate, unknown)
- System returns intent classification as JSON with confidence score
- System routes requests to appropriate service based on intent
- System handles unknown intents with helpful fallback responses
- AI is used only for intent classification, never for eligibility decisions

#### Speech Synthesis
- System generates speech from response text using Amazon Polly
- System stores MP3 audio in S3 with 24-hour lifecycle policy
- System returns pre-signed S3 URL for audio access
- System falls back to text-only response if Polly unavailable
- System selects appropriate voice model based on detected language

#### Structured Response Format
- System returns JSON with transcript, intent, response_text, and audio_url fields
- System provides both text and audio for IVR compatibility
- System supports synchronous request-response pattern

#### Security and Privacy
- System validates audio file size before processing (max 5MB)
- System rate limits voice endpoint separately
- System does not log raw transcripts containing PII
- System sanitizes transcripts before sending to LLM
- System requires JWT authentication for voice processing
- System stores audio temporarily (24-hour S3 lifecycle)

#### IVR Compatibility
- System accepts audio via API Gateway for Lambda processing
- System returns structured response suitable for Amazon Connect
- System supports future IVR integration without code changes

### Conversational Eligibility Session Engine

#### Session Management
- System can initiate eligibility sessions with unique session_id tied to user_id
- System tracks collected answers and identifies missing criteria in real-time
- System expires inactive sessions after 15 minutes
- System stores session state in repository compatible with SQLite and DynamoDB

#### Minimal Question Flow
- System asks only one question at a time
- System determines next question dynamically based on previous answers
- System stops asking questions when eligibility is determined (eligible/ineligible)
- System stops asking questions when all required fields are collected

#### Deterministic Decision Making
- Eligibility decisions are made 100% by deterministic engine, never by AI
- System evaluates partial eligibility after each answer
- System terminates early when required criterion fails
- System provides final eligibility result with deterministic reasoning

#### AI Integration for Natural Language
- AI is used only to convert field names to natural-language questions
- AI is used only to generate grade-3 reading level explanations
- AI prompts are sanitized to prevent injection attacks
- AI never influences or overrides eligibility decisions

#### API Endpoints
- POST /eligibility/start-session returns session_id, next_question, and field_required
- POST /eligibility/answer accepts session_id and answer, returns next_question or final result
- Both endpoints require JWT authentication and tie sessions to user_id
- Endpoints return structured JSON responses with clear status indicators

#### Security and Privacy
- Sessions are tied to authenticated user_id from JWT tokens
- No PII is logged during session processing
- Session data is encrypted at rest and in transit
- Sessions expire and are cleaned up after 15 minutes of inactivity

### Event-Driven Opportunity Radar

#### Domain Layer - Pure Eligibility Logic
- Domain layer provides compute_all_schemes(user_profile) method
- Method returns structured results: {"eligible": [...], "near_eligible": [...], "ineligible": [...]}
- Domain layer contains no database calls or AI calls
- Gap score computation is deterministic and reproducible
- All eligibility logic remains in domain layer

#### Service Layer - Orchestration and Events
- Service layer provides recompute_for_user(user_id) method
- Recomputation flow: Fetch profile → Call domain compute_all_schemes → Store in cache → Publish event
- OPPORTUNITY_RECOMPUTED event includes: user_id, eligible_count, near_eligible_count
- Service layer coordinates between repository, domain, and event bus
- Recomputation runs asynchronously without blocking HTTP requests

#### Repository Layer - Dual Backend Support
- Repository provides save_user_opportunities(user_id, results) method
- Repository provides get_user_opportunities(user_id) method
- SQLite implementation for local/dev environments
- DynamoDB implementation for production (PK=USER#<id>, SK=OPPORTUNITY#LATEST)
- Both implementations maintain identical interface and behavior

#### Event Triggers - Automatic Recomputation
- PROFILE_UPDATED event triggers recomputation for affected user
- SCHEME_ADDED event triggers recomputation for all active users
- CRISIS_ACTIVATED event triggers recomputation with emergency prioritization
- All event handlers call recompute_for_user(user_id) asynchronously
- Crisis mode marks emergency schemes with priority=true

#### Notification Layer - Proactive Alerts
- System listens for OPPORTUNITY_RECOMPUTED events
- System detects when eligible_count increases
- System detects when new near-eligible opportunities unlock
- System publishes NOTIFICATION_READY event for detected changes
- SMS sending deferred (Pinpoint integration later) - event log only

#### Cached Endpoint - Read Separation
- GET /opportunities/cached returns last recomputed results
- Endpoint does not trigger new recomputation
- Endpoint reads from user_opportunity_cache table
- Clear separation between compute layer and read layer
- Authenticated users can only access their own cached results

#### Performance and Scalability
- Recomputation uses FastAPI background tasks for async processing
- HTTP requests return immediately without waiting for recomputation
- System is future-ready for AWS Step Functions orchestration
- Recomputation scales independently from request handling

#### Security and Audit
- Only authenticated users can trigger recomputation
- No cross-user data leakage in cache or events
- Full user profiles not logged in audit entries
- OPPORTUNITY_RECOMPUTED events include timestamp and user_id only
- Audit trail maintains complete recomputation history

#### AI Usage Boundaries
- AI does not compute eligibility or gap scores
- Optional: AI generates human-friendly notification summaries
- Eligibility and gap scoring remain 100% deterministic
- AI used only for presentation, never for computation

### Pilot Success Criteria
- 80% of eligible users complete applications without human assistance
- Average application time reduced by 60% compared to traditional methods
- 90% user satisfaction score in voice feedback
- 50% increase in scheme uptake in pilot region
- Zero data security incidents

### Technical Acceptance
- Voice recognition accuracy >95% for supported languages
- System availability >99.5% during business hours
- Application submission success rate >95%
- Offline functionality works for 24 hours without sync
- Appeals processing time reduced by 40%

### User Experience Acceptance
- Users can complete eligibility check in under 5 minutes
- Voice explanations are understandable to grade 3 literacy level
- SMS summaries contain all essential information
- IVR navigation requires maximum 3 levels deep
- Crisis alerts reach users within 5 minutes of publication

## Success Metrics (KPIs)

### Primary Metrics
- **Application Completion Rate**: Percentage of started applications completed without human help
- **Time to Submission**: Average time from initial query to successful submission
- **Operational Cost Reduction**: Per-beneficiary cost compared to traditional methods
- **User Satisfaction**: NPS score from voice feedback system
- **Scheme Uptake**: Increase in applications compared to baseline

### Secondary Metrics
- **Voice Recognition Accuracy**: Percentage of correctly understood voice commands
- **Offline Usage**: Percentage of interactions completed offline
- **Appeal Success Rate**: Percentage of appeals that result in approval
- **System Reliability**: Uptime and error rates
- **Language Coverage**: Percentage of target population served in preferred language