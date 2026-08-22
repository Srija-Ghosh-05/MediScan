// ===========================
// FILE UPLOAD HANDLING
// ===========================

function handleDragOver(event) {
  event.preventDefault();
  document.getElementById('uploadArea').classList.add('dragover');
}

function handleDragLeave(event) {
  document.getElementById('uploadArea').classList.remove('dragover');
}

function handleDrop(event) {
  event.preventDefault();
  document.getElementById('uploadArea').classList.remove('dragover');
  const file = event.dataTransfer.files[0];
  if (file) processFile(file);
}

function handleFileSelect(event) {
  const file = event.target.files[0];
  if (file) processFile(file);
}

function processFile(file) {
  const allowed = ['application/pdf'];
  if (!allowed.includes(file.type)) {
    alert('Please upload a PDF medical report.');
    return;
  }
  document.getElementById('uploadArea').style.display = 'none';
  document.getElementById('filePreview').style.display = 'block';
  document.getElementById('fileName').textContent = file.name;
  document.getElementById('fileSize').textContent = formatFileSize(file.size);
  window.selectedFile = file;
}

function removeFile() {
  document.getElementById('uploadArea').style.display = 'block';
  document.getElementById('filePreview').style.display = 'none';
  document.getElementById('fileInput').value = '';
  window.selectedFile = null;
}

function formatFileSize(bytes) {
  if (bytes < 1024) return bytes + ' B';
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
  return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
}

// ===========================
// ANALYZE DOCUMENT
// ===========================

function analyzeDocument() {
  if (!window.selectedFile) return;
  document.getElementById('filePreview').style.display = 'none';
  document.getElementById('progressSection').style.display = 'block';

  const step1 = document.getElementById('step1');
  const step2 = document.getElementById('step2');
  const step3 = document.getElementById('step3');
  const line1 = document.getElementById('line1');
  const line2 = document.getElementById('line2');
  const progressText = document.getElementById('progressText');

  // Step 1
  step1.querySelector('.step-circle').classList.add('active');
  progressText.textContent = 'Extracting lab values from your report...';

  const formData = new FormData();
  formData.append('file', window.selectedFile);

  // Call Flask backend /analyze
  fetch('http://localhost:5000/analyze', {
    method: 'POST',
    body: formData
  })
  .then(async res => {
    const data = await res.json();

    if (!res.ok) {
      throw new Error(data.error || 'Unable to analyze the report.');
    }

    return data;
  })
  .then(data => {
    if (!data.success) {
        alert('Error: ' + (data.error || 'Unable to analyze the report.'));
        document.getElementById('progressSection').style.display = 'none';
        document.getElementById('filePreview').style.display = 'block';
        return;
    }

    // Step 2
    step1.querySelector('.step-circle').classList.remove('active');
    step1.querySelector('.step-circle').classList.add('done');
    line1.classList.add('done');
    step2.querySelector('.step-circle').classList.add('active');
    progressText.textContent = 'Generating plain language explanation...';

    // Store results for results page
    sessionStorage.setItem('labResults', JSON.stringify(data.lab_results));
    sessionStorage.setItem('explanation', data.explanation);

    setTimeout(() => {
      // Step 3
      step2.querySelector('.step-circle').classList.remove('active');
      step2.querySelector('.step-circle').classList.add('done');
      line2.classList.add('done');
      step3.querySelector('.step-circle').classList.add('active');
      progressText.textContent = 'Generating plain language summary...';

      setTimeout(() => {
        step3.querySelector('.step-circle').classList.remove('active');
        step3.querySelector('.step-circle').classList.add('done');
        progressText.textContent = 'Done! Loading your results...';

        setTimeout(() => {
          window.location.href = 'results.html';
        }, 600);
      }, 1000);
    }, 1000);
  })
  .catch(err => {
    alert('Connection error. Make sure the Flask server is running.');
    document.getElementById('progressSection').style.display = 'none';
    document.getElementById('filePreview').style.display = 'block';
  });
}

// function simulateProgress() {
//   const step1 = document.getElementById('step1');
//   const step2 = document.getElementById('step2');
//   const step3 = document.getElementById('step3');
//   const line1 = document.getElementById('line1');
//   const line2 = document.getElementById('line2');
//   const progressText = document.getElementById('progressText');

//   step1.querySelector('.step-circle').classList.add('active');
//   progressText.textContent = 'Extracting lab values from your report...';

//   setTimeout(() => {
//     step1.querySelector('.step-circle').classList.remove('active');
//     step1.querySelector('.step-circle').classList.add('done');
//     line1.classList.add('done');
//     step2.querySelector('.step-circle').classList.add('active');
//     progressText.textContent = 'Generating plain language explanation...';
//   }, 1500);

//   setTimeout(() => {
//     step2.querySelector('.step-circle').classList.remove('active');
//     step2.querySelector('.step-circle').classList.add('done');
//     line2.classList.add('done');
//     step3.querySelector('.step-circle').classList.add('active');
//     progressText.textContent = 'Generating plain language summary...';
//   }, 3000);

//   setTimeout(() => {
//     step3.querySelector('.step-circle').classList.remove('active');
//     step3.querySelector('.step-circle').classList.add('done');
//     progressText.textContent = 'Done! Loading your results...';
//     setTimeout(() => {
//       window.location.href = 'results.html';
//     }, 600);
//   }, 4500);
// }

// ===========================
// CHAT FUNCTIONALITY
// ===========================

function sendMessage() {
    const input = document.getElementById('chatInput');
    const message = input.value.trim();

    if (!message) return;

    addChatBubble(message, 'user');

    input.value = '';
    showTypingIndicator();

    // Call Flask backend /chat
    fetch('http://localhost:5000/chat', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify({
            message: message
        })
    })
    .then(res => res.json())
    .then(data => {

        removeTypingIndicator();

        if (!data.success) {
            addChatBubble(
                data.error || 'Sorry, I could not answer your question.',
                'agent'
            );
            return;
        }

        addChatBubble(data.reply, 'agent');
    })
    .catch(err => {

        console.error('Chat error:', err);

        removeTypingIndicator();

        addChatBubble(
            'Connection error. Make sure the Flask server is running.',
            'agent'
        );
    });
}

function addChatBubble(text, type) {
  const chatMessages = document.getElementById('chatMessages');
  if (!chatMessages) return;

  const bubble = document.createElement('div');
  bubble.classList.add('chat-bubble', type);

  if (type === 'agent') {
    const bubbleId = 'bubble_' + Date.now();

    const avatar = document.createElement('div');
    avatar.className = 'agent-avatar';
    avatar.innerHTML = '<i class="fa-solid fa-laptop-medical"></i>';

    const content = document.createElement('div');
    content.className = 'bubble-content';

    const textElement = document.createElement('div');
    textElement.className = 'bubble-text';
    textElement.id = bubbleId;
    textElement.innerHTML = text;

    const speakButton = document.createElement('button');
    speakButton.className = 'bubble-speak-btn';
    speakButton.title = 'Listen to this response';
    speakButton.innerHTML = '<i class="fa-solid fa-volume-low"></i>';

    speakButton.addEventListener('click', () => {
      speakBubble(bubbleId, speakButton);
    });

    content.appendChild(textElement);
    content.appendChild(speakButton);

    bubble.appendChild(avatar);
    bubble.appendChild(content);

  } else {
    const textElement = document.createElement('div');
    textElement.className = 'bubble-text';
    textElement.innerHTML = text;

    bubble.appendChild(textElement);
  }

  chatMessages.appendChild(bubble);
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

function showTypingIndicator() {
  const chatMessages = document.getElementById('chatMessages');
  if (!chatMessages) return;

  const indicator = document.createElement('div');
  indicator.className = 'typing-indicator';
  indicator.id = 'typingIndicator';

  const avatar = document.createElement('div');
  avatar.className = 'agent-avatar';
  avatar.innerHTML = '<i class="fa-solid fa-laptop-medical"></i>';

  const dots = document.createElement('div');
  dots.className = 'typing-dots';
  dots.innerHTML = '<span></span><span></span><span></span>';

  indicator.appendChild(avatar);
  indicator.appendChild(dots);

  chatMessages.appendChild(indicator);
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

function removeTypingIndicator() {
  const indicator = document.getElementById('typingIndicator');
  if (indicator) indicator.remove();
}

function handleChatKeypress(event) {
  if (event.key === 'Enter') sendMessage();
}

// ===========================
// BUBBLE SPEAKER
// ===========================

let currentSpeechButton = null;
let currentSpeechType = null;

function speakBubble(bubbleId, btn) {
  const el = document.getElementById(bubbleId);
  if (!el) return;

  if (!('speechSynthesis' in window)) {
    alert('Speech playback is not supported in your browser.');
    return;
  }

  // Stop current speech if this button is already playing
  if (currentSpeechButton === btn && window.speechSynthesis.speaking) {
    window.speechSynthesis.cancel();
    btn.classList.remove('playing');
    currentSpeechButton = null;
    currentSpeechType = null;
    return;
  }

  // Stop any other speech
  if (window.speechSynthesis.speaking) {
    window.speechSynthesis.cancel();

    if (currentSpeechButton) {
      currentSpeechButton.classList.remove('playing');
    }

    const audioBtn = document.querySelector('.audio-btn');
    if (audioBtn) {
      audioBtn.classList.remove('playing');
    }
  }

  const text = el.textContent.trim();
  if (!text) return;

  const utterance = new SpeechSynthesisUtterance(text);

  utterance.rate = 0.85;
  utterance.pitch = 1;
  utterance.lang = 'en-IN';

  utterance.onstart = () => {
    btn.classList.add('playing');
    currentSpeechButton = btn;
    currentSpeechType = 'bubble';
  };

  utterance.onend = () => {
    btn.classList.remove('playing');
    currentSpeechButton = null;
    currentSpeechType = null;
  };

  utterance.onerror = () => {
    btn.classList.remove('playing');
    currentSpeechButton = null;
    currentSpeechType = null;
  };

  window.speechSynthesis.speak(utterance);
}

// ===========================
// EXPLANATION SPEAKER
// ===========================

let isSpeaking = false;

function playExplanation() {
  const explanationEl = document.getElementById('explanationText');
  const audioBtn = document.querySelector('.audio-btn');
  if (!explanationEl) return;

  if (isSpeaking) {
    window.speechSynthesis.cancel();
    isSpeaking = false;

    if (audioBtn) {
      audioBtn.classList.remove('playing');
    }

    currentSpeechButton = null;
    currentSpeechType = null;
    return;
  }

  if (window.speechSynthesis.speaking) {
    window.speechSynthesis.cancel();

    if (currentSpeechButton) {
      currentSpeechButton.classList.remove('playing');
    }
  }

  if (!('speechSynthesis' in window)) {
    alert('Speech playback is not supported in your browser.');
    return;
  }

  const text = explanationEl.textContent.trim();
  if (!text) return;

  const utterance = new SpeechSynthesisUtterance(text);
  utterance.rate = 0.85;
  utterance.pitch = 1;
  utterance.lang = 'en-IN';

  utterance.onstart = () => {
    isSpeaking = true;
    currentSpeechType = 'explanation';
    if (audioBtn) audioBtn.classList.add('playing');
  };

  utterance.onend = () => {
    isSpeaking = false;
    currentSpeechType = null;
    if (audioBtn) audioBtn.classList.remove('playing');
  };

  utterance.onerror = () => {
    isSpeaking = false;
    currentSpeechType = null;
    if (audioBtn) audioBtn.classList.remove('playing');
  };

  window.speechSynthesis.speak(utterance);
}

// ===========================
// VOICE INPUT
// ===========================

let isListening = false;
let recognition = null;

function toggleMic() {
  if (!('webkitSpeechRecognition' in window) && !('SpeechRecognition' in window)) {
    alert('Voice input is not supported in your browser. Please use Chrome.');
    return;
  }
  if (isListening) {
    stopListening();
  } else {
    startListening();
  }
}

function startListening() {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  recognition = new SpeechRecognition();
  recognition.lang = 'en-IN';
  recognition.continuous = false;
  recognition.interimResults = false;

  recognition.onstart = () => {
    isListening = true;
    const micBtn = document.getElementById('micBtn');
    if (micBtn) micBtn.classList.add('listening');
    const chatInput = document.getElementById('chatInput');
    if (chatInput) chatInput.placeholder = 'Listening...';
  };

  recognition.onresult = (event) => {
    const transcript = event.results[0][0].transcript;
    const chatInput = document.getElementById('chatInput');
    if (chatInput) chatInput.value = transcript;
    stopListening();
  };

  recognition.onerror = (event) => {
    console.error('Speech recognition error:', event.error);

    if (event.error === 'not-allowed') {
      alert('Microphone permission was denied.');
    }

    stopListening();
  };
  recognition.onend = () => { stopListening(); };

  recognition.start();
}

function stopListening() {
  isListening = false;
  if (recognition) recognition.stop();
  const micBtn = document.getElementById('micBtn');
  if (micBtn) micBtn.classList.remove('listening');
  const chatInput = document.getElementById('chatInput');
  if (chatInput) chatInput.placeholder = 'Ask about your diet, symptoms, or next steps...';
}