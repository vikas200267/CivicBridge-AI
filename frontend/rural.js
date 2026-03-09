/* ============================================================
   CivicBridge AI — Rural-Friendly Interface Logic
   Voice-first, multilingual, offline-capable
   ============================================================ */

const API_BASE = 'http://localhost:8000';

// State Management
const state = {
  currentLang: 'hi',
  currentScreen: 'home',
  eligibilityData: {},
  applicationData: {},
  isOnline: navigator.onLine,
  pendingRequests: [],
  mediaRecorder: null,
  audioChunks: [],
};

// ============================================================
// I18N - Translations
// ============================================================

const translations = {
  hi: {
    app_title: '🏛️ सिविक ब्रिज',
    app_subtitle: 'सरकारी योजनाएं - आसान भाषा में',
    tap_speak: 'बोलें और पूछें',
    voice_hint: 'माइक दबाएं और अपना सवाल पूछें',
    find_schemes: 'योजनाएं खोजें',
    check_eligibility: 'पात्रता जांचें',
    apply_scheme: 'आवेदन करें',
    track_application: 'आवेदन ट्रैक करें',
    emergency_help: 'आपातकालीन सहायता',
    back: 'वापस',
    next: 'आगे बढ़ें',
    submit: 'जमा करें',
    track: 'ट्रैक करें',
    stop: 'रोकें',
    please_wait: 'कृपया प्रतीक्षा करें...',
    listening: 'सुन रहे हैं...',
    q_age: 'आपकी उम्र क्या है?',
    q_income: 'आपकी सालाना आय कितनी है?',
    q_education: 'आपकी शिक्षा क्या है?',
    q_state: 'आप किस राज्य से हैं?',
    years: 'साल',
    income_low: '₹50,000 से कम',
    income_medium: '₹50,000 - ₹2,50,000',
    income_high: '₹2,50,000 से ज्यादा',
    edu_8th: '8वीं पास',
    edu_10th: '10वीं पास',
    edu_12th: '12वीं पास',
    edu_graduate: 'स्नातक',
    available_schemes: 'उपलब्ध योजनाएं',
    apply_for_scheme: 'योजना के लिए आवेदन',
    select_scheme: 'योजना चुनें',
    personal_details: 'व्यक्तिगत जानकारी',
    full_name: 'पूरा नाम',
    phone_number: 'मोबाइल नंबर',
    consent_title: 'सहमति',
    consent_text: 'मैं अपनी व्यक्तिगत जानकारी को इस आवेदन के लिए उपयोग करने की अनुमति देता/देती हूं। मेरी जानकारी सुरक्षित रहेगी।',
    i_agree: 'मैं सहमत हूं',
    enter_app_id: 'आवेदन नंबर डालें',
    crisis_message: 'आपातकालीन स्थिति में तुरंत सहायता',
    call_helpline: 'हेल्पलाइन कॉल करें',
    find_shelter: 'नजदीकी शेल्टर खोजें',
    emergency_relief: 'आपातकालीन राहत',
    eligible_for: 'आप पात्र हैं',
    not_eligible: 'आप पात्र नहीं हैं',
    schemes_found: 'योजनाएं मिलीं',
    application_submitted: 'आवेदन जमा हो गया!',
    application_id: 'आवेदन नंबर',
    save_this_number: 'इस नंबर को सुरक्षित रखें',
  },
  en: {
    app_title: '🏛️ CivicBridge',
    app_subtitle: 'Government Schemes - Made Simple',
    tap_speak: 'Tap and Speak',
    voice_hint: 'Press the mic and ask your question',
    find_schemes: 'Find Schemes',
    check_eligibility: 'Check Eligibility',
    apply_scheme: 'Apply',
    track_application: 'Track Application',
    emergency_help: 'Emergency Help',
    back: 'Back',
    next: 'Next',
    submit: 'Submit',
    track: 'Track',
    stop: 'Stop',
    please_wait: 'Please wait...',
    listening: 'Listening...',
    q_age: 'What is your age?',
    q_income: 'What is your annual income?',
    q_education: 'What is your education?',
    q_state: 'Which state are you from?',
    years: 'years',
    income_low: 'Less than ₹50,000',
    income_medium: '₹50,000 - ₹2,50,000',
    income_high: 'More than ₹2,50,000',
    edu_8th: '8th Pass',
    edu_10th: '10th Pass',
    edu_12th: '12th Pass',
    edu_graduate: 'Graduate',
    available_schemes: 'Available Schemes',
    apply_for_scheme: 'Apply for Scheme',
    select_scheme: 'Select Scheme',
    personal_details: 'Personal Details',
    full_name: 'Full Name',
    phone_number: 'Phone Number',
    consent_title: 'Consent',
    consent_text: 'I consent to use my personal information for this application. My data will be kept secure.',
    i_agree: 'I Agree',
    enter_app_id: 'Enter Application ID',
    crisis_message: 'Immediate help in emergency situations',
    call_helpline: 'Call Helpline',
    find_shelter: 'Find Nearby Shelter',
    emergency_relief: 'Emergency Relief',
    eligible_for: 'You are eligible for',
    not_eligible: 'You are not eligible',
    schemes_found: 'schemes found',
    application_submitted: 'Application Submitted!',
    application_id: 'Application ID',
    save_this_number: 'Save this number',
  },
  ta: {
    app_title: '🏛️ சிவிக் பிரிட்ஜ்',
    app_subtitle: 'அரசு திட்டங்கள் - எளிமையாக',
    tap_speak: 'தட்டி பேசுங்கள்',
    voice_hint: 'மைக்கை அழுத்தி உங்கள் கேள்வியைக் கேளுங்கள்',
    find_schemes: 'திட்டங்களைக் கண்டறியவும்',
    check_eligibility: 'தகுதியை சரிபார்க்கவும்',
    apply_scheme: 'விண்ணப்பிக்கவும்',
    track_application: 'விண்ணப்பத்தைக் கண்காணிக்கவும்',
    emergency_help: 'அவசர உதவி',
    back: 'பின்',
    next: 'அடுத்து',
    submit: 'சமர்ப்பிக்கவும்',
    track: 'கண்காணிக்கவும்',
    stop: 'நிறுத்து',
    please_wait: 'தயவுசெய்து காத்திருக்கவும்...',
    listening: 'கேட்கிறது...',
    q_age: 'உங்கள் வயது என்ன?',
    q_income: 'உங்கள் ஆண்டு வருமானம் என்ன?',
    q_education: 'உங்கள் கல்வி என்ன?',
    q_state: 'நீங்கள் எந்த மாநிலத்திலிருந்து?',
    years: 'ஆண்டுகள்',
    income_low: '₹50,000 க்கும் குறைவாக',
    income_medium: '₹50,000 - ₹2,50,000',
    income_high: '₹2,50,000 க்கும் அதிகமாக',
    edu_8th: '8வது தேர்ச்சி',
    edu_10th: '10வது தேர்ச்சி',
    edu_12th: '12வது தேர்ச்சி',
    edu_graduate: 'பட்டதாரி',
    available_schemes: 'கிடைக்கக்கூடிய திட்டங்கள்',
    apply_for_scheme: 'திட்டத்திற்கு விண்ணப்பிக்கவும்',
    select_scheme: 'திட்டத்தைத் தேர்ந்தெடுக்கவும்',
    personal_details: 'தனிப்பட்ட விவரங்கள்',
    full_name: 'முழு பெயர்',
    phone_number: 'தொலைபேசி எண்',
    consent_title: 'ஒப்புதல்',
    consent_text: 'இந்த விண்ணப்பத்திற்கு எனது தனிப்பட்ட தகவலைப் பயன்படுத்த நான் ஒப்புக்கொள்கிறேன். எனது தரவு பாதுகாப்பாக வைக்கப்படும்.',
    i_agree: 'நான் ஒப்புக்கொள்கிறேன்',
    enter_app_id: 'விண்ணப்ப ID ஐ உள்ளிடவும்',
    crisis_message: 'அவசர சூழ்நிலைகளில் உடனடி உதவி',
    call_helpline: 'ஹெல்ப்லைனை அழைக்கவும்',
    find_shelter: 'அருகிலுள்ள தங்குமிடத்தைக் கண்டறியவும்',
    emergency_relief: 'அவசர நிவாரணம்',
    eligible_for: 'நீங்கள் தகுதியுடையவர்',
    not_eligible: 'நீங்கள் தகுதியற்றவர்',
    schemes_found: 'திட்டங்கள் கண்டறியப்பட்டன',
    application_submitted: 'விண்ணப்பம் சமர்ப்பிக்கப்பட்டது!',
    application_id: 'விண்ணப்ப ID',
    save_this_number: 'இந்த எண்ணைச் சேமிக்கவும்',
  },
  kn: {
    app_title: '🏛️ ಸಿವಿಕ್ ಬ್ರಿಡ್ಜ್',
    app_subtitle: 'ಸರ್ಕಾರಿ ಯೋಜನೆಗಳು - ಸರಳವಾಗಿ',
    tap_speak: 'ಟ್ಯಾಪ್ ಮಾಡಿ ಮತ್ತು ಮಾತನಾಡಿ',
    voice_hint: 'ಮೈಕ್ ಒತ್ತಿ ಮತ್ತು ನಿಮ್ಮ ಪ್ರಶ್ನೆ ಕೇಳಿ',
    find_schemes: 'ಯೋಜನೆಗಳನ್ನು ಹುಡುಕಿ',
    check_eligibility: 'ಅರ್ಹತೆ ಪರಿಶೀಲಿಸಿ',
    apply_scheme: 'ಅರ್ಜಿ ಸಲ್ಲಿಸಿ',
    track_application: 'ಅರ್ಜಿ ಟ್ರ್ಯಾಕ್ ಮಾಡಿ',
    emergency_help: 'ತುರ್ತು ಸಹಾಯ',
    back: 'ಹಿಂದೆ',
    next: 'ಮುಂದೆ',
    submit: 'ಸಲ್ಲಿಸಿ',
    track: 'ಟ್ರ್ಯಾಕ್',
    stop: 'ನಿಲ್ಲಿಸಿ',
    please_wait: 'ದಯವಿಟ್ಟು ನಿರೀಕ್ಷಿಸಿ...',
    listening: 'ಕೇಳುತ್ತಿದೆ...',
    q_age: 'ನಿಮ್ಮ ವಯಸ್ಸು ಎಷ್ಟು?',
    q_income: 'ನಿಮ್ಮ ವಾರ್ಷಿಕ ಆದಾಯ ಎಷ್ಟು?',
    q_education: 'ನಿಮ್ಮ ಶಿಕ್ಷಣ ಏನು?',
    q_state: 'ನೀವು ಯಾವ ರಾಜ್ಯದಿಂದ?',
    years: 'ವರ್ಷಗಳು',
    income_low: '₹50,000 ಕ್ಕಿಂತ ಕಡಿಮೆ',
    income_medium: '₹50,000 - ₹2,50,000',
    income_high: '₹2,50,000 ಕ್ಕಿಂತ ಹೆಚ್ಚು',
    edu_8th: '8ನೇ ತರಗತಿ ಉತ್ತೀರ್ಣ',
    edu_10th: '10ನೇ ತರಗತಿ ಉತ್ತೀರ್ಣ',
    edu_12th: '12ನೇ ತರಗತಿ ಉತ್ತೀರ್ಣ',
    edu_graduate: 'ಪದವೀಧರ',
    available_schemes: 'ಲಭ್ಯವಿರುವ ಯೋಜನೆಗಳು',
    apply_for_scheme: 'ಯೋಜನೆಗೆ ಅರ್ಜಿ ಸಲ್ಲಿಸಿ',
    select_scheme: 'ಯೋಜನೆ ಆಯ್ಕೆಮಾಡಿ',
    personal_details: 'ವೈಯಕ್ತಿಕ ವಿವರಗಳು',
    full_name: 'ಪೂರ್ಣ ಹೆಸರು',
    phone_number: 'ಫೋನ್ ಸಂಖ್ಯೆ',
    consent_title: 'ಒಪ್ಪಿಗೆ',
    consent_text: 'ಈ ಅರ್ಜಿಗಾಗಿ ನನ್ನ ವೈಯಕ್ತಿಕ ಮಾಹಿತಿಯನ್ನು ಬಳಸಲು ನಾನು ಒಪ್ಪುತ್ತೇನೆ. ನನ್ನ ಡೇಟಾ ಸುರಕ್ಷಿತವಾಗಿರುತ್ತದೆ.',
    i_agree: 'ನಾನು ಒಪ್ಪುತ್ತೇನೆ',
    enter_app_id: 'ಅರ್ಜಿ ID ನಮೂದಿಸಿ',
    crisis_message: 'ತುರ್ತು ಪರಿಸ್ಥಿತಿಗಳಲ್ಲಿ ತಕ್ಷಣ ಸಹಾಯ',
    call_helpline: 'ಹೆಲ್ಪ್‌ಲೈನ್ ಕರೆ ಮಾಡಿ',
    find_shelter: 'ಹತ್ತಿರದ ಆಶ್ರಯ ಹುಡುಕಿ',
    emergency_relief: 'ತುರ್ತು ಪರಿಹಾರ',
    eligible_for: 'ನೀವು ಅರ್ಹರಾಗಿದ್ದೀರಿ',
    not_eligible: 'ನೀವು ಅರ್ಹರಲ್ಲ',
    schemes_found: 'ಯೋಜನೆಗಳು ಕಂಡುಬಂದಿವೆ',
    application_submitted: 'ಅರ್ಜಿ ಸಲ್ಲಿಸಲಾಗಿದೆ!',
    application_id: 'ಅರ್ಜಿ ID',
    save_this_number: 'ಈ ಸಂಖ್ಯೆಯನ್ನು ಉಳಿಸಿ',
  },
  te: {
    app_title: '🏛️ సివిక్ బ్రిడ్జ్',
    app_subtitle: 'ప్రభుత్వ పథకాలు - సులభంగా',
    tap_speak: 'నొక్కి మాట్లాడండి',
    voice_hint: 'మైక్ నొక్కి మీ ప్రశ్న అడగండి',
    find_schemes: 'పథకాలను కనుగొనండి',
    check_eligibility: 'అర్హతను తనిఖీ చేయండి',
    apply_scheme: 'దరఖాస్తు చేయండి',
    track_application: 'దరఖాస్తును ట్రాక్ చేయండి',
    emergency_help: 'అత్యవసర సహాయం',
    back: 'వెనుకకు',
    next: 'తదుపరి',
    submit: 'సమర్పించండి',
    track: 'ట్రాక్',
    stop: 'ఆపండి',
    please_wait: 'దయచేసి వేచి ఉండండి...',
    listening: 'వింటోంది...',
    q_age: 'మీ వయస్సు ఎంత?',
    q_income: 'మీ వార్షిక ఆదాయం ఎంత?',
    q_education: 'మీ విద్య ఏమిటి?',
    q_state: 'మీరు ఏ రాష్ట్రం నుండి?',
    years: 'సంవత్సరాలు',
    income_low: '₹50,000 కంటే తక్కువ',
    income_medium: '₹50,000 - ₹2,50,000',
    income_high: '₹2,50,000 కంటే ఎక్కువ',
    edu_8th: '8వ తరగతి ఉత్తీర్ణత',
    edu_10th: '10వ తరగతి ఉత్తీర్ణత',
    edu_12th: '12వ తరగతి ఉత్తీర్ణత',
    edu_graduate: 'గ్రాడ్యుయేట్',
    available_schemes: 'అందుబాటులో ఉన్న పథకాలు',
    apply_for_scheme: 'పథకం కోసం దరఖాస్తు',
    select_scheme: 'పథకాన్ని ఎంచుకోండి',
    personal_details: 'వ్యక్తిగత వివరాలు',
    full_name: 'పూర్తి పేరు',
    phone_number: 'ఫోన్ నంబర్',
    consent_title: 'సమ్మతి',
    consent_text: 'ఈ దరఖాస్తు కోసం నా వ్యక్తిగత సమాచారాన్ని ఉపయోగించడానికి నేను సమ్మతిస్తున్నాను. నా డేటా సురక్షితంగా ఉంచబడుతుంది.',
    i_agree: 'నేను అంగీకరిస్తున్నాను',
    enter_app_id: 'దరఖాస్తు ID నమోదు చేయండి',
    crisis_message: 'అత్యవసర పరిస్థితుల్లో తక్షణ సహాయం',
    call_helpline: 'హెల్ప్‌లైన్‌కు కాల్ చేయండి',
    find_shelter: 'సమీపంలోని ఆశ్రయాన్ని కనుగొనండి',
    emergency_relief: 'అత్యవసర సహాయం',
    eligible_for: 'మీరు అర్హులు',
    not_eligible: 'మీరు అర్హులు కాదు',
    schemes_found: 'పథకాలు కనుగొనబడ్డాయి',
    application_submitted: 'దరఖాస్తు సమర్పించబడింది!',
    application_id: 'దరఖాస్తు ID',
    save_this_number: 'ఈ నంబర్‌ను సేవ్ చేయండి',
  },
};

// ============================================================
// Initialization
// ============================================================

document.addEventListener('DOMContentLoaded', () => {
  initializeApp();
  checkOnlineStatus();
  loadSchemes();
});

function initializeApp() {
  // Set initial language
  switchLanguage(state.currentLang);
  
  // Check for pending offline requests
  loadPendingRequests();
  
  // Setup online/offline listeners
  window.addEventListener('online', handleOnline);
  window.addEventListener('offline', handleOffline);
}

// ============================================================
// Language Switching with smooth transition
// ============================================================

function switchLanguage(lang) {
  // Prevent switching to same language
  if (state.currentLang === lang) return;
  
  state.currentLang = lang;
  
  // Add fade effect
  document.body.style.opacity = '0.7';
  
  setTimeout(() => {
    // Update active button
    document.querySelectorAll('.lang-btn').forEach(btn => {
      btn.classList.toggle('active', btn.dataset.lang === lang);
    });
    
    // Update all i18n elements
    document.querySelectorAll('[data-i18n]').forEach(el => {
      const key = el.dataset.i18n;
      if (translations[lang] && translations[lang][key]) {
        el.textContent = translations[lang][key];
      }
    });
    
    // Update HTML lang attribute
    document.documentElement.lang = lang;
    
    // Reload schemes with new language
    loadSchemes();
    
    // Restore opacity
    document.body.style.opacity = '1';
    
    // Show toast
    const langNames = {
      hi: 'हिंदी',
      en: 'English',
      ta: 'தமிழ்',
      kn: 'ಕನ್ನಡ',
      te: 'తెలుగు'
    };
    showToast(`✓ Language changed to ${langNames[lang]}`, 'success');
    
    // Haptic feedback
    if (navigator.vibrate) {
      navigator.vibrate(30);
    }
  }, 150);
}

function t(key) {
  return translations[state.currentLang][key] || key;
}

// ============================================================
// Navigation with smooth transitions
// ============================================================

function navigateTo(screenName) {
  // Hide all screens with fade out
  document.querySelectorAll('.screen').forEach(screen => {
    screen.classList.remove('active');
  });
  
  // Show target screen with fade in (slight delay for smooth transition)
  setTimeout(() => {
    const targetScreen = document.getElementById(`${screenName}Screen`);
    if (targetScreen) {
      targetScreen.classList.add('active');
      state.currentScreen = screenName;
      
      // Scroll to top smoothly
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }
  }, 100);
  
  // Reset wizard if navigating to eligibility or apply
  if (screenName === 'eligibility') {
    resetEligibilityWizard();
  } else if (screenName === 'apply') {
    resetApplyWizard();
  }
}

// ============================================================
// Voice Input
// ============================================================

async function startVoiceInput() {
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    showToast('❌ Voice input not supported on this device', 'error');
    return;
  }
  
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    
    state.mediaRecorder = new MediaRecorder(stream);
    state.audioChunks = [];
    
    state.mediaRecorder.ondataavailable = (event) => {
      state.audioChunks.push(event.data);
    };
    
    state.mediaRecorder.onstop = async () => {
      const audioBlob = new Blob(state.audioChunks, { type: 'audio/wav' });
      await processVoiceInput(audioBlob);
      stream.getTracks().forEach(track => track.stop());
    };
    
    state.mediaRecorder.start();
    
    // Show voice modal with animation
    const modal = document.getElementById('voiceModal');
    modal.classList.remove('hidden');
    document.getElementById('voiceBtn').classList.add('recording');
    
    // Add pulsing animation to voice button
    showToast('🎤 Listening...', 'info');
    
    // Haptic feedback
    if (navigator.vibrate) {
      navigator.vibrate([50, 100, 50]);
    }
    
  } catch (error) {
    console.error('Voice input error:', error);
    showToast('❌ Could not access microphone. Please check permissions.', 'error');
  }
}

function stopVoiceInput() {
  if (state.mediaRecorder && state.mediaRecorder.state === 'recording') {
    state.mediaRecorder.stop();
  }
  document.getElementById('voiceModal').classList.add('hidden');
  document.getElementById('voiceBtn').classList.remove('recording');
}

async function processVoiceInput(audioBlob) {
  showLoading(true);
  
  try {
    const formData = new FormData();
    formData.append('audio_file', audioBlob, 'voice.wav');
    formData.append('language', state.currentLang === 'hi' ? 'hi-IN' : 'en-IN');
    
    const response = await fetch(`${API_BASE}/voice/process`, {
      method: 'POST',
      body: formData,
    });
    
    if (!response.ok) throw new Error('Voice processing failed');
    
    const result = await response.json();
    
    // Show transcript
    document.getElementById('voiceTranscript').textContent = result.transcript || '';
    
    // Handle response
    if (result.audio_url) {
      playAudioResponse(result.audio_url);
    }
    
    // Navigate based on intent
    handleVoiceIntent(result);
    
  } catch (error) {
    console.error('Voice processing error:', error);
    alert('Voice processing failed. Please try again.');
  } finally {
    showLoading(false);
  }
}

function playAudioResponse(audioUrl) {
  const audio = new Audio(audioUrl);
  audio.play().catch(err => console.error('Audio playback error:', err));
}

function handleVoiceIntent(result) {
  const intent = result.intent || 'unknown';
  
  switch (intent) {
    case 'check_eligibility':
      navigateTo('eligibility');
      break;
    case 'find_opportunities':
      navigateTo('schemes');
      break;
    case 'apply_for_scheme':
      navigateTo('apply');
      break;
    case 'check_application_status':
      navigateTo('track');
      break;
    case 'crisis_help':
      navigateTo('crisis');
      break;
    default:
      // Show response text
      alert(result.response_text || 'I can help you with government schemes');
  }
}

// ============================================================
// Schemes
// ============================================================

const SCHEMES = [
  {
    id: 'SCH001',
    icon: '🎓',
    badge: '✨',
    color: '#3b82f6',
    name_hi: 'राष्ट्रीय छात्रवृत्ति',
    name_en: 'National Scholarship',
    name_ta: 'தேசிய உதவித்தொகை',
    name_kn: 'ರಾಷ್ಟ್ರೀಯ ವಿದ್ಯಾರ್ಥಿವೇತನ',
    name_te: 'జాతీయ స్కాలర్‌షిప్',
    desc_hi: 'गरीब छात्रों के लिए छात्रवृत्ति',
    desc_en: 'Scholarship for poor students',
    desc_ta: 'ஏழை மாணவர்களுக்கான உதவித்தொகை',
    desc_kn: 'ಬಡ ವಿದ್ಯಾರ್ಥಿಗಳಿಗೆ ವಿದ್ಯಾರ್ಥಿವೇತನ',
    desc_te: 'పేద విద్యార్థులకు స్కాలర్‌షిప్',
  },
  {
    id: 'SCH002',
    icon: '🛠️',
    badge: '💼',
    color: '#10b981',
    name_hi: 'कौशल प्रशिक्षण',
    name_en: 'Skill Training',
    name_ta: 'திறன் பயிற்சி',
    name_kn: 'ಕೌಶಲ್ಯ ತರಬೇತಿ',
    name_te: 'నైపుణ్య శిక్షణ',
    desc_hi: 'बेरोजगार युवाओं के लिए मुफ्त प्रशिक्षण',
    desc_en: 'Free training for unemployed youth',
    desc_ta: 'வேலையில்லாத இளைஞர்களுக்கு இலவச பயிற்சி',
    desc_kn: 'ನಿರುದ್ಯೋಗಿ ಯುವಕರಿಗೆ ಉಚಿತ ತರಬೇತಿ',
    desc_te: 'నిరుద్యోగ యువతకు ఉచిత శిక్షణ',
  },
  {
    id: 'SCH003',
    icon: '🌊',
    badge: '🆘',
    color: '#ef4444',
    name_hi: 'बाढ़ राहत',
    name_en: 'Flood Relief',
    name_ta: 'வெள்ள நிவாரணம்',
    name_kn: 'ಪ್ರವಾಹ ಪರಿಹಾರ',
    name_te: 'వరద సహాయం',
    desc_hi: 'बाढ़ प्रभावित परिवारों के लिए सहायता',
    desc_en: 'Aid for flood-affected families',
    desc_ta: 'வெள்ளத்தால் பாதிக்கப்பட்ட குடும்பங்களுக்கு உதவி',
    desc_kn: 'ಪ್ರವಾಹ ಪೀಡಿತ ಕುಟುಂಬಗಳಿಗೆ ಸಹಾಯ',
    desc_te: 'వరద బాధిత కుటుంబాలకు సహాయం',
  },
];

function loadSchemes() {
  const schemeList = document.getElementById('schemeList');
  const schemeSelect = document.getElementById('schemeSelect');
  
  if (!schemeList || !schemeSelect) return;
  
  const lang = state.currentLang;
  
  // Add loading animation
  schemeList.innerHTML = '<div style="text-align:center;padding:40px;color:var(--text-light);">⏳ Loading...</div>';
  
  // Simulate slight delay for smooth loading (remove in production if not needed)
  setTimeout(() => {
    schemeList.innerHTML = SCHEMES.map((scheme, index) => `
      <div class="scheme-card" onclick="selectSchemeForApplication('${scheme.id}')" style="animation-delay: ${index * 0.1}s">
        <div class="scheme-icon">${scheme.icon}</div>
        <div>
          <div class="scheme-name">${scheme[`name_${lang}`]}</div>
          <div class="scheme-desc">${scheme[`desc_${lang}`]}</div>
        </div>
      </div>
    `).join('');
    
    schemeSelect.innerHTML = SCHEMES.map(scheme => `
      <button class="option-btn" onclick="selectSchemeForApplication('${scheme.id}')">
        <span class="option-icon">${scheme.icon}</span>
        <span>${scheme[`name_${lang}`]}</span>
      </button>
    `).join('');
  }, 300);
}

// ============================================================
// Eligibility Wizard
// ============================================================

let currentStep = 1;

function resetEligibilityWizard() {
  currentStep = 1;
  state.eligibilityData = {};
  showStep(1);
  updateProgress(0);
}

function showStep(stepNum) {
  document.querySelectorAll('.wizard-step').forEach(step => {
    step.classList.remove('active');
  });
  
  // Handle both numeric steps and named steps like 'Results'
  const stepId = typeof stepNum === 'number' ? `step${stepNum}` : `step${stepNum}`;
  const stepElement = document.getElementById(stepId);
  
  if (stepElement) {
    stepElement.classList.add('active');
  } else {
    console.error(`Step element not found: ${stepId}`);
  }
}

function nextStep(stepNum) {
  // Validate current step
  if (currentStep === 1) {
    const age = document.getElementById('ageInput').value;
    if (!age || age < 0) {
      alert(t('please_enter_age') || 'Please enter your age');
      return;
    }
    state.eligibilityData.age = parseInt(age);
  }
  
  currentStep = stepNum;
  showStep(stepNum);
  updateProgress((stepNum - 1) * 25);
}

function selectIncome(income) {
  state.eligibilityData.income = income;
  nextStep(3);
}

function selectEducation(education) {
  state.eligibilityData.education = education;
  nextStep(4);
}

function selectState(stateName) {
  state.eligibilityData.state = stateName;
  checkEligibility();
}

function updateProgress(percent) {
  document.getElementById('eligibilityProgress').style.width = `${percent}%`;
}

async function checkEligibility() {
  showLoading(true);
  updateProgress(100);
  
  // Show skeleton loading in results
  const container = document.getElementById('eligibilityResults');
  container.innerHTML = `
    <div class="skeleton-card">
      <div class="skeleton-icon"></div>
      <div class="skeleton-text"></div>
      <div class="skeleton-text short"></div>
    </div>
  `;
  
  // Show results step immediately
  showStep('Results');
  
  try {
    const response = await apiCall('/check-eligibility', {
      method: 'POST',
      body: JSON.stringify({
        user_profile: state.eligibilityData,
      }),
    });
    
    // Small delay for smooth transition
    await new Promise(resolve => setTimeout(resolve, 300));
    
    displayEligibilityResults(response);
    
    // Show success toast
    if (response.eligible_count > 0) {
      showToast(`🎉 You're eligible for ${response.eligible_count} schemes!`, 'success');
    }
    
  } catch (error) {
    console.error('Eligibility check error:', error);
    container.innerHTML = `
      <div class="result-card result-error">
        <div class="result-icon">😔</div>
        <div class="result-title">Error</div>
        <div class="result-text">
          ${error.message || 'Error checking eligibility. Please try again.'}
        </div>
        <button class="btn-primary" style="margin-top: 20px;" onclick="resetEligibilityWizard()">
          Try Again
        </button>
      </div>
    `;
    showToast('❌ Error checking eligibility', 'error');
  } finally {
    showLoading(false);
  }
}

// Add skeleton loading CSS
const skeletonStyle = document.createElement('style');
skeletonStyle.textContent = `
  .skeleton-card {
    background: var(--card-bg);
    border-radius: var(--radius-lg);
    padding: var(--spacing-xl);
    text-align: center;
    animation: pulse 1.5s ease-in-out infinite;
  }
  
  .skeleton-icon {
    width: 80px;
    height: 80px;
    background: linear-gradient(90deg, #e2e8f0 25%, #f1f5f9 50%, #e2e8f0 75%);
    background-size: 200% 100%;
    animation: shimmer 1.5s infinite;
    border-radius: 50%;
    margin: 0 auto var(--spacing-md);
  }
  
  .skeleton-text {
    height: 24px;
    background: linear-gradient(90deg, #e2e8f0 25%, #f1f5f9 50%, #e2e8f0 75%);
    background-size: 200% 100%;
    animation: shimmer 1.5s infinite;
    border-radius: 8px;
    margin: var(--spacing-sm) auto;
    max-width: 300px;
  }
  
  .skeleton-text.short {
    max-width: 200px;
  }
  
  @keyframes shimmer {
    0% {
      background-position: -200% 0;
    }
    100% {
      background-position: 200% 0;
    }
  }
`;
document.head.appendChild(skeletonStyle);

function displayEligibilityResults(results) {
  const container = document.getElementById('eligibilityResults');
  const eligibleCount = results.eligible_count || 0;
  const totalSchemes = results.total_schemes || 0;
  
  // Add celebration animation for eligible results
  if (eligibleCount > 0) {
    createConfetti();
  }
  
  let html = `
    <div class="result-card ${eligibleCount > 0 ? 'result-success' : 'result-error'}">
      <div class="result-icon">${eligibleCount > 0 ? '🎉' : '😔'}</div>
      <div class="result-title">
        ${eligibleCount > 0 ? t('eligible_for') : t('not_eligible')}
      </div>
      <div class="result-text">
        ${eligibleCount} / ${totalSchemes} ${t('schemes_found')}
      </div>
  `;
  
  if (results.results && results.results.length > 0) {
    html += '<div style="margin-top: 20px;">';
    results.results.forEach(result => {
      if (result.eligible) {
        html += `
          <div class="scheme-card" style="margin-bottom: 12px; border-left: 4px solid var(--success-solid);">
            <div class="scheme-icon">✅</div>
            <div>
              <div class="scheme-name">${result.scheme_name}</div>
              <div style="color: var(--success-solid); font-weight: 600; margin-top: 8px;">
                ${t('eligible_for')}
              </div>
            </div>
          </div>
        `;
      }
    });
    html += '</div>';
  }
  
  html += `
      <button class="btn-primary" style="margin-top: 20px;" onclick="navigateTo('apply')">
        ${t('apply_scheme')} →
      </button>
    </div>
  `;
  
  container.innerHTML = html;
}

// Confetti animation for success
function createConfetti() {
  const colors = ['#2563eb', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6'];
  const confettiCount = 50;
  
  for (let i = 0; i < confettiCount; i++) {
    setTimeout(() => {
      const confetti = document.createElement('div');
      confetti.style.position = 'fixed';
      confetti.style.width = '10px';
      confetti.style.height = '10px';
      confetti.style.backgroundColor = colors[Math.floor(Math.random() * colors.length)];
      confetti.style.left = Math.random() * window.innerWidth + 'px';
      confetti.style.top = '-10px';
      confetti.style.opacity = '1';
      confetti.style.transform = 'rotate(' + Math.random() * 360 + 'deg)';
      confetti.style.transition = 'all 3s ease-out';
      confetti.style.pointerEvents = 'none';
      confetti.style.zIndex = '9999';
      confetti.style.borderRadius = '50%';
      
      document.body.appendChild(confetti);
      
      setTimeout(() => {
        confetti.style.top = window.innerHeight + 'px';
        confetti.style.opacity = '0';
        confetti.style.transform = 'rotate(' + (Math.random() * 720) + 'deg)';
      }, 10);
      
      setTimeout(() => confetti.remove(), 3000);
    }, i * 30);
  }
}

// ============================================================
// Application Wizard
// ============================================================

let applyStep = 1;

function resetApplyWizard() {
  applyStep = 1;
  state.applicationData = {};
  showApplyStep(1);
  updateApplyProgress(0);
  loadSchemes(); // Refresh scheme list
}

function showApplyStep(stepNum) {
  document.querySelectorAll('#applyScreen .wizard-step').forEach(step => {
    step.classList.remove('active');
  });
  document.getElementById(`applyStep${stepNum}`).classList.add('active');
}

function selectSchemeForApplication(schemeId) {
  state.applicationData.scheme_id = schemeId;
  applyNextStep(2);
}

function applyNextStep(stepNum) {
  // Validate current step
  if (applyStep === 2) {
    const name = document.getElementById('nameInput').value.trim();
    const phone = document.getElementById('phoneInput').value.trim();
    
    if (!name) {
      alert(t('please_enter_name') || 'Please enter your name');
      return;
    }
    if (!phone || phone.length !== 10) {
      alert(t('please_enter_phone') || 'Please enter valid 10-digit phone number');
      return;
    }
    
    state.applicationData.name = name;
    state.applicationData.phone = phone;
  }
  
  applyStep = stepNum;
  showApplyStep(stepNum);
  updateApplyProgress((stepNum - 1) * 33);
}

function updateApplyProgress(percent) {
  document.getElementById('applyProgress').style.width = `${percent}%`;
}

async function submitApplication() {
  const consent = document.getElementById('consentCheck').checked;
  
  if (!consent) {
    showToast('⚠️ ' + (t('consent_required') || 'Please provide consent to continue'), 'error');
    // Shake the consent checkbox
    const consentLabel = document.querySelector('label[for="consentCheck"]');
    consentLabel.style.animation = 'shake 0.5s ease';
    setTimeout(() => consentLabel.style.animation = '', 500);
    return;
  }
  
  showLoading(true);
  updateApplyProgress(100);
  
  try {
    const response = await apiCall('/apply', {
      method: 'POST',
      body: JSON.stringify({
        user_id: 'rural_user_' + Date.now(),
        scheme_id: state.applicationData.scheme_id,
        form_data: {
          name: state.applicationData.name,
          phone: state.applicationData.phone,
        },
        consent: true,
      }),
    });
    
    displayApplicationSuccess(response);
    showApplyStep('Success');
    
  } catch (error) {
    console.error('Application submission error:', error);
    
    // Show error with retry option
    const container = document.getElementById('applicationResult');
    container.innerHTML = `
      <div class="result-card result-error">
        <div class="result-icon">😔</div>
        <div class="result-title">Submission Failed</div>
        <div class="result-text">
          ${error.message || 'Error submitting application. Please try again.'}
        </div>
        <button class="btn-primary" style="margin-top: 20px;" onclick="submitApplication()">
          🔄 Retry
        </button>
        <button class="btn-secondary" style="margin-top: 12px; width: 100%;" onclick="resetApplyWizard()">
          ← Start Over
        </button>
      </div>
    `;
    
    showToast('❌ Application submission failed', 'error');
  } finally {
    showLoading(false);
  }
}

function displayApplicationSuccess(result) {
  const container = document.getElementById('applicationResult');
  
  // Show success confetti
  createConfetti();
  
  // Play success sound (if available)
  playSuccessSound();
  
  container.innerHTML = `
    <div class="result-card result-success">
      <div class="result-icon">🎉</div>
      <div class="result-title">${t('application_submitted')}</div>
      <div class="result-text" style="margin-top: 20px;">
        <strong>${t('application_id')}:</strong><br>
        <div style="font-size: 24px; font-weight: 700; color: var(--primary-solid); margin: 12px 0; padding: 16px; background: rgba(37, 99, 235, 0.1); border-radius: 12px; letter-spacing: 2px;">
          ${result.application_id}
        </div>
        <div style="color: var(--text-light); font-size: 16px;">
          📋 ${t('save_this_number')}
        </div>
      </div>
      <button class="btn-primary" style="margin-top: 20px;" onclick="copyToClipboard('${result.application_id}')">
        📋 Copy Application ID
      </button>
      <button class="btn-secondary" style="margin-top: 12px; width: 100%;" onclick="navigateTo('track')">
        ${t('track_application')} →
      </button>
    </div>
  `;
}

// Copy to clipboard with feedback
function copyToClipboard(text) {
  if (navigator.clipboard) {
    navigator.clipboard.writeText(text).then(() => {
      showToast('✅ Copied to clipboard!', 'success');
      if (navigator.vibrate) {
        navigator.vibrate([50, 100, 50]);
      }
    }).catch(() => {
      showToast('❌ Failed to copy', 'error');
    });
  } else {
    // Fallback for older browsers
    const textarea = document.createElement('textarea');
    textarea.value = text;
    textarea.style.position = 'fixed';
    textarea.style.opacity = '0';
    document.body.appendChild(textarea);
    textarea.select();
    try {
      document.execCommand('copy');
      showToast('✅ Copied to clipboard!', 'success');
    } catch (err) {
      showToast('❌ Failed to copy', 'error');
    }
    document.body.removeChild(textarea);
  }
}

// Toast notification system
function showToast(message, type = 'info') {
  const toast = document.createElement('div');
  toast.className = `toast toast-${type}`;
  toast.textContent = message;
  toast.style.cssText = `
    position: fixed;
    bottom: 20px;
    left: 50%;
    transform: translateX(-50%) translateY(100px);
    background: ${type === 'success' ? '#10b981' : type === 'error' ? '#ef4444' : '#3b82f6'};
    color: white;
    padding: 16px 24px;
    border-radius: 12px;
    font-weight: 600;
    font-size: 16px;
    box-shadow: 0 8px 24px rgba(0,0,0,0.2);
    z-index: 10000;
    transition: transform 0.3s cubic-bezier(0.68, -0.55, 0.265, 1.55);
  `;
  
  document.body.appendChild(toast);
  
  setTimeout(() => {
    toast.style.transform = 'translateX(-50%) translateY(0)';
  }, 10);
  
  setTimeout(() => {
    toast.style.transform = 'translateX(-50%) translateY(100px)';
    setTimeout(() => toast.remove(), 300);
  }, 3000);
}

// Play success sound (simple beep using Web Audio API)
function playSuccessSound() {
  try {
    const audioContext = new (window.AudioContext || window.webkitAudioContext)();
    const oscillator = audioContext.createOscillator();
    const gainNode = audioContext.createGain();
    
    oscillator.connect(gainNode);
    gainNode.connect(audioContext.destination);
    
    oscillator.frequency.value = 800;
    oscillator.type = 'sine';
    
    gainNode.gain.setValueAtTime(0.3, audioContext.currentTime);
    gainNode.gain.exponentialRampToValueAtTime(0.01, audioContext.currentTime + 0.5);
    
    oscillator.start(audioContext.currentTime);
    oscillator.stop(audioContext.currentTime + 0.5);
  } catch (e) {
    // Audio not supported, silently fail
  }
}

// ============================================================
// Track Application
// ============================================================

async function trackApplication() {
  const appId = document.getElementById('trackInput').value.trim();
  
  if (!appId) {
    alert(t('enter_app_id'));
    return;
  }
  
  showLoading(true);
  
  try {
    const response = await apiCall(`/status/${encodeURIComponent(appId)}`);
    displayTrackingResults(response);
  } catch (error) {
    console.error('Tracking error:', error);
    alert('Application not found. Please check the ID.');
  } finally {
    showLoading(false);
  }
}

function displayTrackingResults(app) {
  const container = document.getElementById('trackResults');
  
  const statusIcons = {
    draft: '📝',
    submitted: '📤',
    under_review: '🔍',
    approved: '✅',
    rejected: '❌',
  };
  
  container.innerHTML = `
    <div class="result-card" style="margin-top: 20px;">
      <div class="result-icon">${statusIcons[app.status] || '📊'}</div>
      <div class="result-title">${app.status.toUpperCase()}</div>
      <div class="result-text">
        <strong>${t('application_id')}:</strong> ${app.application_id}<br>
        <strong>Scheme:</strong> ${app.scheme_id}
      </div>
    </div>
  `;
}

// ============================================================
// Crisis Mode
// ============================================================

function callEmergency() {
  window.location.href = 'tel:1800-XXX-XXXX';
}

function findShelter() {
  alert('Finding nearest shelter... (Feature coming soon)');
}

function emergencyRelief() {
  navigateTo('apply');
}

// ============================================================
// Offline Support
// ============================================================

function checkOnlineStatus() {
  state.isOnline = navigator.onLine;
  const banner = document.getElementById('offlineBanner');
  
  if (!state.isOnline) {
    banner.classList.remove('hidden');
  } else {
    banner.classList.add('hidden');
    processPendingRequests();
  }
}

function handleOnline() {
  state.isOnline = true;
  checkOnlineStatus();
}

function handleOffline() {
  state.isOnline = false;
  checkOnlineStatus();
}

function savePendingRequest(request) {
  state.pendingRequests.push(request);
  localStorage.setItem('pendingRequests', JSON.stringify(state.pendingRequests));
}

function loadPendingRequests() {
  const saved = localStorage.getItem('pendingRequests');
  if (saved) {
    state.pendingRequests = JSON.parse(saved);
  }
}

async function processPendingRequests() {
  if (state.pendingRequests.length === 0) return;
  
  for (const request of state.pendingRequests) {
    try {
      await apiCall(request.url, request.options);
    } catch (error) {
      console.error('Failed to process pending request:', error);
    }
  }
  
  state.pendingRequests = [];
  localStorage.removeItem('pendingRequests');
}

// ============================================================
// API Helper
// ============================================================

async function apiCall(path, options = {}) {
  if (!state.isOnline) {
    savePendingRequest({ url: path, options });
    throw new Error('Offline - request saved for later');
  }
  
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...options.headers,
    },
    ...options,
  });
  
  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || 'Request failed');
  }
  
  return response.json();
}

// ============================================================
// UI Helpers with enhanced feedback
// ============================================================

function showLoading(show) {
  const overlay = document.getElementById('loadingOverlay');
  if (show) {
    overlay.classList.remove('hidden');
    // Add slight vibration on mobile if supported
    if (navigator.vibrate) {
      navigator.vibrate(50);
    }
  } else {
    overlay.classList.add('hidden');
  }
}

// Add visual feedback for button clicks
document.addEventListener('DOMContentLoaded', () => {
  // Add ripple effect to all buttons
  document.addEventListener('click', (e) => {
    const button = e.target.closest('button, .action-card, .scheme-card, .option-btn');
    if (button && !button.classList.contains('no-ripple')) {
      createRipple(e, button);
      
      // Haptic feedback on mobile
      if (navigator.vibrate) {
        navigator.vibrate(10);
      }
    }
  });
});

function createRipple(event, element) {
  const ripple = document.createElement('span');
  const rect = element.getBoundingClientRect();
  const size = Math.max(rect.width, rect.height);
  const x = event.clientX - rect.left - size / 2;
  const y = event.clientY - rect.top - size / 2;
  
  ripple.style.width = ripple.style.height = size + 'px';
  ripple.style.left = x + 'px';
  ripple.style.top = y + 'px';
  ripple.style.position = 'absolute';
  ripple.style.borderRadius = '50%';
  ripple.style.background = 'rgba(255, 255, 255, 0.6)';
  ripple.style.transform = 'scale(0)';
  ripple.style.animation = 'ripple 0.6s ease-out';
  ripple.style.pointerEvents = 'none';
  
  element.style.position = 'relative';
  element.style.overflow = 'hidden';
  element.appendChild(ripple);
  
  setTimeout(() => ripple.remove(), 600);
}

// Add ripple animation to CSS dynamically
const style = document.createElement('style');
style.textContent = `
  @keyframes ripple {
    to {
      transform: scale(4);
      opacity: 0;
    }
  }
`;
document.head.appendChild(style);

// ============================================================
// Service Worker for Offline Support
// ============================================================

if ('serviceWorker' in navigator) {
  navigator.serviceWorker.register('/sw.js').catch(err => {
    console.log('Service Worker registration failed:', err);
  });
}
