import { useCallback, useEffect, useRef, useState } from 'react';

interface SpeechRecognitionInstance {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((event: any) => void) | null;
  onerror: ((event: any) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

export function useSpeech(language: 'en' | 'ta') {
  const [isListening, setIsListening] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [speechError, setSpeechError] = useState<string | null>(null);
  const recognitionRef = useRef<SpeechRecognitionInstance | null>(null);
  const submittedRef = useRef(false);
  const intentionalStopRef = useRef(false);

  const SpeechRecCtor =
    typeof window !== 'undefined'
      ? (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition
      : null;

  const isRecognitionSupported = Boolean(SpeechRecCtor);
  const isSynthesisSupported = typeof window !== 'undefined' && 'speechSynthesis' in window;

  useEffect(() => {
    return () => {
      intentionalStopRef.current = true;
      recognitionRef.current?.stop();
      if (isSynthesisSupported) {
        window.speechSynthesis.cancel();
      }
    };
  }, [isSynthesisSupported]);

  const stopSpeaking = useCallback(() => {
    if (isSynthesisSupported) {
      window.speechSynthesis.cancel();
    }
    setIsSpeaking(false);
  }, [isSynthesisSupported]);

  const startListening = useCallback(
    (onTranscript: (text: string) => void) => {
      setSpeechError(null);
      if (!SpeechRecCtor) {
        setSpeechError('Voice input is not supported in this browser. You can type your question instead.');
        return;
      }
      if (isListening) return;
      stopSpeaking();
      submittedRef.current = false;
      intentionalStopRef.current = false;
      try {
        const recognition: SpeechRecognitionInstance = new SpeechRecCtor();
        recognition.lang = language === 'ta' ? 'ta-IN' : 'en-IN';
        recognition.continuous = false;
        recognition.interimResults = false;

        recognition.onresult = (event: any) => {
          if (submittedRef.current) return;
          const transcript = event.results?.[0]?.[0]?.transcript?.trim();
          if (transcript) {
            submittedRef.current = true;
            onTranscript(transcript);
          }
        };
        recognition.onerror = (event: any) => {
          if (event.error === 'aborted' && intentionalStopRef.current) {
            setIsListening(false);
            return;
          }
          if (event.error === 'not-allowed' || event.error === 'service-not-allowed') {
            setSpeechError('Microphone permission was denied. Allow microphone access or type your message.');
          } else if (event.error === 'no-speech') {
            setSpeechError('No speech detected. Please try speaking again.');
          } else if (event.error === 'audio-capture') {
            setSpeechError('No working microphone was found on this device.');
          } else if (event.error === 'network') {
            setSpeechError('Speech recognition requires browser network connectivity.');
          } else {
            setSpeechError(`Voice recognition error: ${event.error}`);
          }
          setIsListening(false);
        };
        recognition.onend = () => {
          setIsListening(false);
        };

        recognitionRef.current = recognition;
        setIsListening(true);
        recognition.start();
      } catch {
        setSpeechError('Unable to start voice recognition. Please type your message.');
        setIsListening(false);
      }
    },
    [SpeechRecCtor, isListening, language, stopSpeaking]
  );

  const stopListening = useCallback(() => {
    intentionalStopRef.current = true;
    recognitionRef.current?.stop();
    setIsListening(false);
  }, []);

  const speak = useCallback(
    (text: string) => {
      if (!isSynthesisSupported) {
        setSpeechError('Read-aloud is not supported in this browser.');
        return;
      }
      setSpeechError(null);
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = language === 'ta' ? 'ta-IN' : 'en-IN';
      utterance.rate = 0.98;
      utterance.onstart = () => setIsSpeaking(true);
      utterance.onend = () => setIsSpeaking(false);
      utterance.onerror = () => setIsSpeaking(false);
      window.speechSynthesis.speak(utterance);
    },
    [isSynthesisSupported, language]
  );

  return {
    isRecognitionSupported,
    isSynthesisSupported,
    isListening,
    isSpeaking,
    speechError,
    setSpeechError,
    startListening,
    stopListening,
    speak,
    stopSpeaking,
  };
}
