const socket = io('http://127.0.0.1:5000'); // Connect to the Socket.IO server
const statusDiv = document.getElementById('status');
const conversationLog = document.getElementById('conversation-log');
const startButton = document.getElementById('startButton');
const stopButton = document.getElementById('stopButton');

let audioContext;
let analyser;
let microphone;
let scriptProcessor;

const audioQueue = [];
let isPlayingAudio = false;

// Function to play audio from base64 string
function playAudio(base64Audio, callback = () => {}) {
    if (!audioContext) {
        audioContext = new (window.AudioContext || window.webkitAudioContext)();
    }

    const audioData = atob(base64Audio); // Decode base64
    const arrayBuffer = new ArrayBuffer(audioData.length);
    const view = new Uint8Array(arrayBuffer);
    for (let i = 0; i < audioData.length; i++) {
        view[i] = audioData.charCodeAt(i);
    }

    audioContext.decodeAudioData(arrayBuffer, (buffer) => {
        const source = audioContext.createBufferSource();
        source.buffer = buffer;
        source.connect(audioContext.destination);
        source.onended = () => {
            console.log("Audio playback ended.");
            isPlayingAudio = false;
            processAudioQueue(); // Play next in queue
            callback();
        };
        source.start(0);
        isPlayingAudio = true;
    }, (e) => {
        console.error("Error decoding audio data:", e);
        isPlayingAudio = false;
        processAudioQueue();
        callback();
    });
}

function processAudioQueue() {
    if (audioQueue.length > 0 && !isPlayingAudio) {
        const nextAudio = audioQueue.shift();
        playAudio(nextAudio.data, nextAudio.callback);
    }
}

// Function to append messages to conversation log
function appendMessage(sender, text) {
    const messageDiv = document.createElement('div');
    messageDiv.classList.add(sender === 'user' ? 'user-message' : 'assistant-message');
    messageDiv.textContent = text;
    conversationLog.appendChild(messageDiv);
    conversationLog.scrollTop = conversationLog.scrollHeight; // Scroll to bottom
}

// --- Socket.IO Event Handlers ---
socket.on('connect', () => {
    console.log('Connected to server');
});

socket.on('assistant_status', (data) => {
    statusDiv.textContent = data.message;
    console.log('Assistant Status:', data.status, data.message);
});

socket.on('user_query', (data) => {
    appendMessage('user', data.text_tamil);
});

socket.on('response', (data) => {
    appendMessage('assistant', `(Tamil) ${data.text_tamil}`);
    appendMessage('assistant', `(English) ${data.text_english}`);
});

socket.on('play_audio_english', (data) => {
    console.log("Received English audio to play.");
    audioQueue.push({ data: data.audio_data, callback: () => console.log("English audio played.") });
    processAudioQueue();
});

socket.on('play_audio_tamil', (data) => {
    console.log("Received Tamil audio to play.");
    audioQueue.push({ data: data.audio_data, callback: () => console.log("Tamil audio played.") });
    processAudioQueue();
});


// --- Frontend Controls (Manual Activation) ---
startButton.addEventListener('click', () => {
    // This button could optionally send a signal to the backend
    // to manually activate the assistant if hotword detection isn't desired.
    // For this example, the backend is always listening for hotword.
    // If no hotword, you'd need a way to tell the backend to start listening for a command.
    // E.g., socket.emit('activate_manual_listening');
    statusDiv.textContent = "Assistant is active. Waiting for your command.";
    console.log("Manual activation requested.");
    startButton.disabled = true;
    stopButton.disabled = false;
});

stopButton.addEventListener('click', () => {
    // This button could optionally send a signal to the backend
    // to deactivate the assistant's command listening mode.
    // E.g., socket.emit('deactivate_manual_listening');
    statusDiv.textContent = "Assistant is in standby (hotword detection active).";
    console.log("Manual deactivation requested.");
    startButton.disabled = false;
    stopButton.disabled = true;
});