# Implementation Plan: CivicBridge AI

## Overview

This implementation plan breaks down the CivicBridge AI platform into discrete, manageable coding tasks using Python. The approach follows a microservices architecture with AWS integration, starting with core services and progressively adding advanced features. Each task builds incrementally toward a complete civic access platform with voice-first, multilingual, and offline-capable functionality.

A key enhancement in this implementation is the Conversational Eligibility Session Engine, which enables minimal-question, conversational eligibility assessment. This engine strictly separates deterministic logic (domain layer) from AI-powered natural language generation (service layer), ensuring that eligibility decisions remain 100% deterministic while providing a natural conversational experience.

Another major enhancement is the Event-Driven Opportunity Radar, which transforms the opportunity discovery system from request-driven to event-driven. The system automatically recomputes eligibility and gap scores when user profiles change, new schemes are added, or crisis mode activates. This architecture uses an EventBus for decoupled communication, maintains pure deterministic logic in the domain layer, and processes recomputations asynchronously without blocking HTTP requests. The implementation supports dual backends (SQLite for dev, DynamoDB for production) and is future-ready for AWS Step Functions orchestration.

## Tasks

- [ ] 1. Set up project foundation and core infrastructure
  - Create Python project structure with FastAPI framework
  - Set up AWS SDK configuration and environment management
  - Configure logging, monitoring, and health check endpoints
  - Implement basic API Gateway integration with Lambda handlers
  - _Requirements: 10.1, 10.5_

- [ ] 2. Implement Policy Translator Service
  - [ ] 2.1 Create policy document parser and data models
    - Implement PolicyDocument, Translation, and Explanation data models
    - Create document parsing logic for PDF and text policy files
    - Set up policy database schema with DynamoDB integration
    - _Requirements: 1.1, 1.3_
  
  - [ ]* 2.2 Write property test for policy translation accuracy
    - **Property 1: Policy Translation Accuracy and Completeness**
    - **Validates: Requirements 1.1, 1.3, 1.4**
  
  - [ ] 2.3 Implement multilingual translation engine
    - Integrate Amazon Translate for initial translation
    - Add post-processing for legal term simplification
    - Implement caching layer for translated content
    - _Requirements: 1.1, 1.4_
  
  - [ ] 2.4 Create voice explanation generator
    - Integrate Amazon Polly for text-to-speech conversion
    - Implement voice explanation formatting and pacing
    - Add support for multiple Indian languages (Hindi, Tamil)
    - _Requirements: 1.2_
  
  - [ ]* 2.5 Write property test for voice interface support
    - **Property 2: Comprehensive Voice Interface Support**
    - **Validates: Requirements 1.2, 2.6, 5.1, 9.4**

- [ ] 3. Implement Eligibility Engine Service
  - [ ] 3.1 Create eligibility assessment framework
    - Implement EligibilityRule, UserProfile, and Assessment data models
    - Create rule engine for evaluating eligibility criteria
    - Build conversational question generator
    - _Requirements: 2.1, 2.2, 2.3_
  
  - [ ]* 3.2 Write property test for real-time eligibility assessment
    - **Property 3: Real-time Eligibility Assessment**
    - **Validates: Requirements 2.1, 2.2, 2.3, 2.4**
  
  - [ ] 3.3 Implement Conversational Eligibility Session Engine - Domain Layer
    - Create `domain/eligibility_session.py` with pure logic (no AI calls)
    - Implement `EligibilitySession` class to track state (collected answers, satisfied/failed/remaining criteria)
    - Implement `SessionManager` for session lifecycle (create, update, expire)
    - Implement `CriteriaEvaluator` for deterministic eligibility evaluation
    - Implement `NextFieldSelector` to determine next required field based on scheme and collected answers
    - _Requirements: FR2.1.1, FR2.1.2, FR2.1.4, FR2.1.5, FR2.2.1, FR2.2.2, FR2.2.3_
  
  - [ ]* 3.4 Write property tests for session domain logic
    - **Property 21: Eligibility Session Initiation**
    - **Property 22: Real-Time Session State Tracking**
    - **Property 25: Single Question Per Response**
    - **Property 26: Dynamic Question Selection**
    - **Property 27: Early Termination on Determination**
    - **Property 28: Completion Detection**
    - **Property 29: Partial Eligibility Evaluation**
    - **Validates: Requirements FR2.1.1, FR2.1.2, FR2.1.3, FR2.1.4, FR2.1.5, FR2.2.2, FR2.2.3**
  
  - [ ] 3.5 Implement Conversational Eligibility Session Engine - Repository Layer
    - Create `repositories/eligibility_session_repository.py` with abstract interface
    - Implement `SQLiteSessionRepository` for local/dev storage
    - Implement `DynamoDBSessionRepository` for production storage
    - Add session expiration and cleanup logic (15-minute timeout)
    - Implement encryption at rest using AWS KMS
    - _Requirements: FR2.1.6, NFR3.5, NFR3.6_
  
  - [ ]* 3.6 Write property tests for session repository
    - **Property 23: Session Expiration**
    - **Property 24: Storage Backend Compatibility**
    - **Property 34: Session Data Encryption**
    - **Validates: Requirements FR2.1.6, NFR3.5**
  
  - [ ] 3.7 Implement Conversational Eligibility Session Engine - Service Layer
    - Create `services/eligibility_session_service.py` for orchestration
    - Implement `EligibilitySessionService` to coordinate domain, repository, and AI
    - Implement `QuestionGenerator` using SecureLLMClient to convert field names to natural questions
    - Implement `ExplanationGenerator` using SecureLLMClient for grade-3 explanations
    - Implement `PromptSanitizer` to prevent prompt injection attacks
    - Ensure AI is ONLY used for natural language, never for eligibility decisions
    - _Requirements: FR2.1.4, FR2.2.4, FR2.3.1, FR2.3.2, FR2.3.3, NFR3.8_
  
  - [ ]* 3.8 Write property tests for service layer
    - **Property 30: Final Result Structure**
    - **Property 31: Prompt Injection Prevention**
    - **Property 33: PII Logging Prevention**
    - **Validates: Requirements FR2.2.1, FR2.3.2, FR2.3.3, NFR3.7, NFR3.8**
  
  - [ ] 3.9 Implement Conversational Eligibility Session Engine - API Layer
    - Add `POST /api/v1/eligibility/start-session` endpoint in routes.py
    - Add `POST /api/v1/eligibility/answer` endpoint in routes.py
    - Implement JWT authentication and user_id extraction
    - Implement request validation and error handling
    - Ensure sessions are tied to authenticated user_id
    - Return structured JSON responses with proper status indicators
    - _Requirements: FR2.1.1, NFR3.6_
  
  - [ ]* 3.10 Write property tests for API endpoints
    - **Property 32: API Response Structure and Authentication**
    - **Validates: Requirements NFR3.6**
  
  - [ ] 3.11 Implement user profile management (legacy)
    - Create secure user data storage with encryption
    - Implement profile update and re-evaluation triggers
    - Add consent management for data collection
    - _Requirements: 2.5, 8.1, 8.2_
  
  - [ ]* 3.12 Write property test for eligibility re-evaluation (legacy)
    - **Property 16: Eligibility Re-evaluation on Profile Changes**
    - **Validates: Requirements 2.5**

- [ ] 4. Checkpoint - Core services validation
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 5. Implement Action Engine Service
  - [ ] 5.1 Create application processing framework
    - Implement Application, FormMapping, and Submission data models
    - Create form auto-population logic using user profile data
    - Build consent collection and verification system
    - _Requirements: 3.1, 3.2_
  
  - [ ]* 5.2 Write property test for automated application processing
    - **Property 4: Automated Application Processing with Consent**
    - **Validates: Requirements 3.1, 3.2, 3.3, 3.4**
  
  - [ ] 5.3 Implement application submission and tracking
    - Create Step Functions workflow for application processing
    - Implement retry logic with exponential backoff for failures
    - Add status tracking and user notification system
    - _Requirements: 3.3, 3.4, 3.5_
  
  - [ ]* 5.4 Write property test for application status tracking
    - **Property 17: Application Status Tracking and Updates**
    - **Validates: Requirements 3.5**
  
  - [ ] 5.5 Create document collection guidance system
    - Implement document requirement analysis
    - Create voice-guided document collection instructions
    - Add document validation and upload handling
    - _Requirements: 3.6_
  
  - [ ]* 5.6 Write property test for document collection guidance
    - **Property 18: Document Collection Guidance**
    - **Validates: Requirements 3.6**

- [ ] 6. Implement Voice Interface Service
  - [ ] 6.1 Create speech processing pipeline
    - Integrate Amazon Transcribe for speech-to-text
    - Implement intent recognition using natural language processing
    - Create session management for voice conversations
    - _Requirements: 5.1, 5.4_
  
  - [ ] 6.2 Implement multi-modal fallback system
    - Create SMS fallback for voice recognition failures
    - Implement IVR integration using Amazon Connect
    - Add data compression for 2G network optimization
    - _Requirements: 5.4, 5.5, 5.6_
  
  - [ ]* 6.3 Write property test for multi-channel accessibility
    - **Property 7: Multi-Channel Accessibility**
    - **Validates: Requirements 5.4, 5.5, 5.6**

- [ ] 6. Implement Voice Interface Service
  - [ ] 6.1 Implement infrastructure layer for audio processing
    - Create `infrastructure/voice/speech.py` with transcribe_audio() function
    - Integrate Amazon Transcribe for speech-to-text (batch mode initially)
    - Implement fallback to Web Speech API simulation when AWS unavailable
    - Add automatic language detection (English, Hindi minimum)
    - Create synthesize_speech() function using Amazon Polly
    - Store MP3 audio in S3 with 24-hour lifecycle policy
    - Return pre-signed S3 URLs for audio access
    - Implement fallback to text-only when Polly unavailable
    - _Requirements: FR6.1.1, FR6.1.2, FR6.1.3, FR6.1.4, FR6.1.5, FR6.3.1, FR6.3.2, FR6.3.3, FR6.3.4_
  
  - [ ]* 6.2 Write property tests for audio infrastructure
    - **Property 35: Audio Transcription Accuracy**
    - **Property 36: Transcription Fallback Behavior**
    - **Property 37: Automatic Language Detection**
    - **Property 41: Speech Synthesis with S3 Storage**
    - **Property 42: Speech Synthesis Fallback**
    - **Property 43: Language-Appropriate Voice Selection**
    - **Property 50: Temporary Audio Storage with Lifecycle**
    - **Validates: Requirements FR6.1.2, FR6.1.3, FR6.1.4, FR6.1.5, FR6.3.1, FR6.3.2, FR6.3.3, FR6.3.4, FR6.3.5, NFR3.3**
  
  - [ ] 6.3 Implement voice service layer for orchestration
    - Create `services/voice_service.py` for voice processing orchestration
    - Implement intent classification using SecureLLMClient with Bedrock
    - Return JSON with intent and confidence: {"intent": "check_eligibility|apply|status|crisis|translate|unknown", "confidence": float}
    - Implement service routing based on detected intent
    - Route check_eligibility → Eligibility Engine
    - Route apply → Action Engine
    - Route status → Application Status Service
    - Route crisis → Crisis Mode Service
    - Route translate → Policy Translator
    - Handle unknown intents with fallback responses
    - Generate simplified spoken responses using LLM
    - Ensure AI is ONLY used for intent classification and response generation, never for eligibility decisions
    - _Requirements: FR6.2.1, FR6.2.2, FR6.2.3, FR6.2.4, FR6.5_
  
  - [ ]* 6.4 Write property tests for voice service layer
    - **Property 38: Intent Classification Completeness**
    - **Property 39: Intent-Based Service Routing**
    - **Property 40: AI Usage Boundaries in Voice Pipeline**
    - **Validates: Requirements FR6.2.1, FR6.2.2, FR6.2.3, FR6.2.4, FR6.5**
  
  - [ ] 6.5 Implement voice API endpoint
    - Add `POST /api/v1/voice/process` endpoint in routes.py
    - Accept multipart/form-data with audio_file binary
    - Validate audio file size (max 5MB)
    - Implement JWT authentication and user_id extraction
    - Call voice_service to process audio
    - Return structured JSON: {"transcript": "...", "intent": "...", "response_text": "...", "audio_url": "..."}
    - Implement rate limiting separately for voice endpoint
    - Ensure no raw transcript logging (PII protection)
    - Sanitize transcripts before sending to LLM
    - _Requirements: FR6.4, FR6.6.1, FR6.6.2, NFR3.1, NFR3.2, NFR3.4, NFR3.5, NFR3.7_
  
  - [ ]* 6.6 Write property tests for voice API endpoint
    - **Property 44: Structured Voice Response Format**
    - **Property 45: IVR-Compatible Response Format**
    - **Property 46: Voice Endpoint Rate Limiting**
    - **Property 47: Transcript PII Protection**
    - **Property 48: Transcript Sanitization Before LLM**
    - **Property 49: Voice Endpoint Authentication**
    - **Validates: Requirements FR6.4, FR6.6.2, NFR3.2, NFR3.4, NFR3.5, NFR3.7**
  
  - [ ] 6.7 Create multi-modal fallback system (legacy)
    - Create SMS fallback for voice recognition failures
    - Implement IVR integration using Amazon Connect
    - Add data compression for 2G network optimization
    - _Requirements: 5.4, 5.5, 5.6_
  
  - [ ]* 6.8 Write property test for multi-channel accessibility (legacy)
    - **Property 7: Multi-Channel Accessibility**
    - **Validates: Requirements 5.4, 5.5, 5.6**

- [ ] 7. Checkpoint - Voice pipeline validation
  - Ensure all voice pipeline tests pass, ask the user if questions arise.

- [ ] 8. Implement Event-Driven Opportunity Radar Service
  - [ ] 8.1 Implement domain layer for opportunity computation
    - Create `domain/opportunity_radar.py` with pure deterministic logic
    - Implement `compute_all_schemes(user_profile)` method
    - Return structured results: {"eligible": [...], "near_eligible": [...], "ineligible": [...]}
    - Compute gap scores deterministically for near-eligible schemes
    - Ensure no database calls or AI calls in domain layer
    - _Requirements: FR4.1, FR4.2, FR4.4_
  
  - [ ]* 8.2 Write property tests for domain layer
    - **Property 54: Deterministic Opportunity Computation**
    - **Validates: Requirements FR4.1, FR4.2, FR4.4**
  
  - [ ] 8.3 Implement repository layer for opportunity cache
    - Create `repositories/opportunity_repository.py` with abstract interface
    - Implement `save_user_opportunities(user_id, results)` method
    - Implement `get_user_opportunities(user_id)` method
    - Create `SQLiteOpportunityRepository` for local/dev storage
    - Create `DynamoDBOpportunityRepository` for production (PK=USER#<id>, SK=OPPORTUNITY#LATEST)
    - Ensure both implementations maintain identical interface
    - _Requirements: NFR6.7_
  
  - [ ]* 8.4 Write property tests for repository layer
    - **Property 56: Dual Backend Storage Compatibility**
    - **Property 60: No Cross-User Data Leakage in Opportunity Cache**
    - **Validates: Requirements NFR6.7**
  
  - [ ] 8.5 Implement service layer for opportunity recomputation
    - Create `services/opportunity_service.py` for orchestration
    - Implement `recompute_for_user(user_id)` method
    - Flow: Fetch user profile → Call domain compute_all_schemes → Store in cache → Publish OPPORTUNITY_RECOMPUTED event
    - Use FastAPI BackgroundTasks for async processing
    - Ensure HTTP requests return immediately without waiting
    - Publish events to EventBus with signed payloads
    - _Requirements: FR4.6.2, FR4.6.3, FR4.6.4, NFR6.5, NFR6.6_
  
  - [ ]* 8.6 Write property tests for service layer
    - **Property 57: Async Recomputation Without Blocking**
    - **Property 59: Opportunity Recomputation Audit Trail**
    - **Validates: Requirements NFR6.5, NFR6.6, NFR7.5, NFR7.6**
  
  - [ ] 8.7 Implement event handlers for automatic recomputation
    - Create event handler for PROFILE_UPDATED event
    - Trigger recompute_for_user(user_id) when profile changes
    - Create event handler for SCHEME_ADDED event
    - Trigger recompute_for_user() for all active users when new scheme added
    - Create event handler for CRISIS_ACTIVATED event
    - Trigger recompute_for_user() for all users with emergency prioritization
    - Ensure all handlers run asynchronously
    - _Requirements: FR4.6.1, FR4.7.1, FR4.7.2, FR4.8.1, FR4.8.2_
  
  - [ ]* 8.8 Write property tests for event handlers
    - **Property 51: Event-Driven Opportunity Recomputation on Profile Change**
    - **Property 52: Event-Driven Opportunity Recomputation on New Scheme**
    - **Property 53: Crisis Mode Opportunity Prioritization**
    - **Validates: Requirements FR4.6.1, FR4.6.2, FR4.6.3, FR4.6.4, FR4.7.1, FR4.7.2, FR4.7.3, FR4.8.1, FR4.8.2, FR4.8.3, FR4.8.4**
  
  - [ ] 8.9 Implement notification handler for opportunity changes
    - Create `notification_handler_opportunity.py` to listen for OPPORTUNITY_RECOMPUTED events
    - Detect when eligible_count increases
    - Detect when new near-eligible opportunities unlock
    - Publish NOTIFICATION_READY event when changes detected
    - Include opportunity summary in event payload
    - Do NOT send SMS yet (Pinpoint integration deferred) - event log only
    - _Requirements: FR4.10.1, FR4.10.2, FR4.10.3, FR4.10.4_
  
  - [ ]* 8.10 Write property tests for notification handler
    - **Property 58: Notification Detection on Opportunity Changes**
    - **Validates: Requirements FR4.10.1, FR4.10.2, FR4.10.3, FR4.10.4**
  
  - [ ] 8.11 Implement cached opportunities API endpoint
    - Add `GET /api/v1/opportunities/cached` endpoint in routes.py
    - Implement JWT authentication and user_id extraction
    - Call repository to get cached results for user
    - Return cached results without triggering recomputation
    - Ensure users can only access their own cached results
    - Return 404 if no cached results found
    - _Requirements: FR4.9.1, FR4.9.2, FR4.9.3_
  
  - [ ]* 8.12 Write property tests for cached endpoint
    - **Property 55: Opportunity Cache Read Separation**
    - **Validates: Requirements FR4.9.1, FR4.9.2, FR4.9.3**
  
  - [ ] 8.13 Integrate EventBus with opportunity service (legacy)
    - Ensure EventBus supports signed events
    - Verify CrisisService already publishes CRISIS_ACTIVATED events
    - Add ProfileService to publish PROFILE_UPDATED events
    - Add SchemeService to publish SCHEME_ADDED events
    - _Requirements: FR4.6.1, FR4.7.1, FR4.8.1_
  
  - [ ] 8.14 Create opportunity matching engine (legacy)
    - Implement scheme analysis and user profile matching algorithms
    - Create notification prioritization logic (deadline, benefit value)
    - Build multi-channel notification system (voice, SMS, app)
    - _Requirements: 4.1, 4.3, 4.4_
  
  - [ ]* 8.15 Write property test for proactive opportunity matching (legacy)
    - **Property 5: Proactive Opportunity Matching and Notification**
    - **Validates: Requirements 4.1, 4.2, 4.3, 4.4**
  
  - [ ] 8.16 Implement notification preferences and frequency management (legacy)
    - Create user preference management system
    - Implement notification frequency limiting and scheduling
    - Add notification delivery tracking and confirmation
    - _Requirements: 4.2, 4.5_

- [ ] 9. Implement offline-first functionality
  - [ ] 9.1 Create offline data synchronization system
    - Implement local data caching with SQLite
    - Create sync queue for offline operations
    - Build conflict resolution for data synchronization
    - _Requirements: 5.2, 5.3_
  
  - [ ]* 9.2 Write property test for offline functionality with sync
    - **Property 6: Offline-First Functionality with Sync**
    - **Validates: Requirements 5.2, 5.3**
  
  - [ ] 9.3 Implement core offline capabilities
    - Cache essential policies and schemes for offline access
    - Enable offline eligibility assessment for cached schemes
    - Create offline application drafting with sync on reconnection
    - _Requirements: 1.5, 5.2_

- [ ] 10. Checkpoint - Core functionality validation
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 11. Implement Crisis Mode and Emergency Response
  - [ ] 11.1 Create crisis mode activation system
    - Implement emergency scheme prioritization logic
    - Create multi-channel crisis alert broadcasting
    - Build expedited processing workflows for emergency applications
    - _Requirements: 6.1, 6.2, 6.3_
  
  - [ ]* 11.2 Write property test for crisis mode emergency response
    - **Property 8: Crisis Mode Emergency Response**
    - **Validates: Requirements 6.1, 6.2, 6.3, 6.4**
  
  - [ ] 11.3 Implement high-load resilience
    - Add circuit breakers and rate limiting for crisis conditions
    - Implement graceful degradation under network stress
    - Create direct field agent and emergency service access
    - _Requirements: 6.4, 6.5_

- [ ] 12. Implement Appeals Handler Service
  - [ ] 12.1 Create rejection analysis and appeal generation
    - Implement rejection reason parsing and simplification
    - Create appeal ground identification logic
    - Build appeal letter generation with supporting arguments
    - _Requirements: 7.1, 7.2, 7.3_
  
  - [ ]* 12.2 Write property test for appeals processing
    - **Property 9: Appeals Processing and Escalation**
    - **Validates: Requirements 7.1, 7.2, 7.3, 7.4**
  
  - [ ] 12.3 Implement appeal escalation and tracking
    - Create complexity assessment for field agent escalation
    - Implement appeal status tracking and user notifications
    - Add field agent workflow integration
    - _Requirements: 7.4, 7.5_
  
  - [ ]* 12.4 Write property test for appeal status tracking
    - **Property 19: Appeal Status Tracking**
    - **Validates: Requirements 7.5**

- [ ] 13. Implement comprehensive data protection and security
  - [ ] 13.1 Create data protection framework
    - Implement encryption for all personal data using AWS KMS
    - Create explicit consent collection and management system
    - Build tamper-evident audit logging system
    - _Requirements: 8.1, 8.2, 8.4_
  
  - [ ]* 13.2 Write property test for comprehensive data protection
    - **Property 10: Comprehensive Data Protection**
    - **Validates: Requirements 8.1, 8.2, 8.4, 8.5, 8.6**
  
  - [ ] 13.3 Implement data retention and user rights
    - Create automated data deletion based on retention policies
    - Implement user data access, correction, and deletion capabilities
    - Add secure government data sharing with authentication
    - _Requirements: 8.3, 8.5, 8.6_
  
  - [ ]* 13.4 Write property test for data retention and cleanup
    - **Property 15: Data Retention and Cleanup**
    - **Validates: Requirements 8.3**

- [ ] 14. Implement multi-language support system
  - [ ] 14.1 Create comprehensive language management
    - Implement language switching with session continuity
    - Add support for Hindi, Tamil, and Bengali in addition to English
    - Create cultural appropriateness validation for translations
    - _Requirements: 9.1, 9.2, 9.3_
  
  - [ ]* 14.2 Write property test for multi-language session continuity
    - **Property 11: Multi-Language Session Continuity**
    - **Validates: Requirements 9.1, 9.2, 9.5**
  
  - [ ] 14.3 Implement language fallback and quality assurance
    - Create graceful fallback when content unavailable in preferred language
    - Implement translation quality scoring and validation
    - Add voice synthesis quality optimization for Indian languages
    - _Requirements: 9.4, 9.5_

- [ ] 15. Implement performance optimization and scalability
  - [ ] 15.1 Create performance monitoring and optimization
    - Implement response time tracking for 3-second eligibility query target
    - Add load balancing and auto-scaling configuration
    - Create graceful degradation under high load conditions
    - _Requirements: 10.1, 10.2_
  
  - [ ]* 15.2 Write property test for performance and scalability
    - **Property 12: Performance and Scalability Under Load**
    - **Validates: Requirements 10.1, 10.2, 10.3, 10.5**
  
  - [ ] 15.3 Implement concurrent user support and data consistency
    - Configure system to support 100,000 concurrent users
    - Implement data consistency mechanisms during scaling operations
    - Add uptime monitoring and alerting for 99.5% target
    - _Requirements: 10.3, 10.4, 10.5_
  
  - [ ]* 15.4 Write property test for data consistency during scaling
    - **Property 20: Data Consistency During Scaling**
    - **Validates: Requirements 10.4**

- [ ] 16. Implement explainable decision making system
  - [ ] 16.1 Create decision explanation framework
    - Implement clear reasoning generation for all eligibility decisions
    - Create missing requirement identification with fulfillment guidance
    - Build complex logic breakdown into simple, understandable steps
    - _Requirements: 11.1, 11.2, 11.3_
  
  - [ ]* 16.2 Write property test for explainable decision making
    - **Property 13: Explainable Decision Making**
    - **Validates: Requirements 11.1, 11.2, 11.3, 11.4, 11.5**
  
  - [ ] 16.3 Implement explanation delivery system
    - Create on-demand detailed explanation generation
    - Implement explanation delivery in user's preferred language and method
    - Add explanation quality validation and user feedback collection
    - _Requirements: 11.4, 11.5_

- [ ] 17. Implement field agent support system
  - [ ] 17.1 Create field agent interface and tools
    - Implement complete user interaction history access for agents
    - Create decision support tools with policy references
    - Build agent action logging with timestamps and identification
    - _Requirements: 12.1, 12.2, 12.3_
  
  - [ ]* 17.2 Write property test for field agent support and audit trail
    - **Property 14: Field Agent Support and Audit Trail**
    - **Validates: Requirements 12.1, 12.2, 12.3, 12.4, 12.5**
  
  - [ ] 17.3 Implement agent decision workflows
    - Create justification requirements for agent decisions
    - Implement approval workflows for agent overrides
    - Add proper authorization and audit trail maintenance
    - _Requirements: 12.4, 12.5_

- [ ] 18. Integration and system wiring
  - [ ] 18.1 Integrate all microservices
    - Connect Policy Translator, Eligibility Engine, Action Engine, and Opportunity Radar
    - Implement API Gateway routing and load balancing
    - Create end-to-end workflow orchestration
    - _Requirements: All core requirements_
  
  - [ ] 18.2 Implement government API integration adapters
    - Create Aadhaar verification integration (sandbox for demo)
    - Implement UPI payment gateway integration (mock for demo)
    - Add DigiLocker document integration (sandbox for demo)
    - _Requirements: 3.1, 8.5_
  
  - [ ]* 18.3 Write integration tests for end-to-end workflows
    - Test complete user journey from policy inquiry to application submission
    - Validate voice-first interaction flows including voice pipeline
    - Test crisis mode and emergency response workflows
    - _Requirements: All requirements_

- [ ] 19. Final system validation and deployment preparation
  - [ ] 19.1 Comprehensive system testing
    - Run all property tests with 100+ iterations each
    - Validate performance under simulated load
    - Test offline functionality and synchronization
    - _Requirements: All requirements_
  
  - [ ] 19.2 Security and compliance validation
    - Conduct security audit of data protection measures
    - Validate privacy compliance and consent management
    - Test audit trail integrity and tamper detection
    - _Requirements: 8.1, 8.2, 8.4, 8.5, 8.6_
  
  - [ ] 19.3 Deployment configuration and monitoring setup
    - Configure AWS infrastructure with CloudFormation/CDK
    - Set up CloudWatch monitoring and alerting
    - Create deployment pipeline with automated testing
    - _Requirements: 10.5_

- [ ] 20. Final checkpoint - Complete system validation
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP development
- Each task references specific requirements for traceability and validation
- Property tests validate universal correctness properties with minimum 100 iterations
- Unit tests focus on specific examples, edge cases, and integration points
- Checkpoints ensure incremental validation and provide opportunities for user feedback
- Government integrations use sandbox/mock services for demonstration with production-ready adapters
- The implementation prioritizes voice-first, offline-capable, and multilingual functionality
- AWS services are leveraged for scalability, reliability, and integration with existing infrastructure
- The Conversational Eligibility Session Engine (tasks 3.3-3.10) implements a minimal-question approach where:
  - Domain layer contains pure deterministic logic (no AI calls)
  - Service layer orchestrates AI for natural language only
  - Repository layer supports both SQLite (dev) and DynamoDB (production)
  - API layer enforces JWT authentication and session ownership
  - Sessions expire after 15 minutes and ask only required questions
  - Early termination occurs when eligibility is determined
- The Voice-First Interaction Pipeline (tasks 6.1-6.6) implements complete audio processing where:
  - Infrastructure layer handles transcription (Amazon Transcribe) and synthesis (Amazon Polly)
  - Service layer orchestrates intent detection (Bedrock) and service routing
  - AI is used only for intent classification and response generation, never for eligibility decisions
  - Audio files are stored temporarily in S3 with 24-hour lifecycle
  - System is IVR-ready for future Amazon Connect integration
  - Minimum 8 new tests added for voice pipeline functionality
- The Event-Driven Opportunity Radar (tasks 8.1-8.13) implements automatic opportunity recomputation where:
  - Domain layer contains pure deterministic logic for computing eligibility across all schemes
  - Service layer orchestrates async recomputation using FastAPI BackgroundTasks
  - Repository layer supports both SQLite (dev) and DynamoDB (production) for opportunity cache
  - Event handlers listen for PROFILE_UPDATED, SCHEME_ADDED, and CRISIS_ACTIVATED events
  - Notification handler detects new opportunities and publishes NOTIFICATION_READY events
  - Cached endpoint provides read-only access without triggering recomputation
  - System is future-ready for AWS Step Functions orchestration
  - Minimum 10 new tests added for event-driven opportunity functionality