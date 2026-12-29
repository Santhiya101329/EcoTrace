import React, { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Bot,
  Loader2,
  MessageCircle,
  Mic,
  MicOff,
  RotateCcw,
  Send,
  Square,
  Trash2,
  Volume2,
  X,
} from 'lucide-react';
import { apiRequest } from '../../services/api';
import { useAuth } from '../../hooks/useAuth';
import { useSpeech } from '../../hooks/useSpeech';
import { ConfirmationDialog } from '../ui/ConfirmationDialog';
import type { AiChatMessageItem, AiSuggestedAction } from '../../types';

const WELCOME_MSG =
  "Hello! I'm EcoTrace AI Assistant. I can help you book e-waste pickups, understand pickup statuses, track your items, and learn about responsible e-waste disposal. How can I help?";

const ROLE_PROMPTS: Record<string, string[]> = {
  public: [
    'How does EcoTrace work?',
    'What e-waste items can I recycle?',
    'How do I track a QR passport?',
  ],
  customer: [
    'Where is my pickup request?',
    'How do I book a pickup?',
    'Is my certificate verified?',
  ],
  collector: [
    'What are my pending pickups?',
    'How does photo proof and GPS verification work?',
    'How do I trigger an SOS alert?',
  ],
  recycler: [
    'Which items are waiting for receipt?',
    'How do I upload a certificate?',
    'Which certificates need attention?',
  ],
  admin: [
    'How many requests are pending?',
    'Are there unresolved safety alerts?',
    'Explain bulk pickup grouping',
  ],
};

export function AiChatbot() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [language, setLanguage] = useState<'en' | 'ta'>(user?.preferred_language === 'ta' ? 'ta' : 'en');
  const [voiceMode, setVoiceMode] = useState(false);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [aiStatus, setAiStatus] = useState<'unknown' | 'configured' | 'unconfigured'>('unknown');
  const [inputNotice, setInputNotice] = useState<string | null>(null);
  const [pendingConfirmAction, setPendingConfirmAction] = useState<AiSuggestedAction | null>(null);
  const [messages, setMessages] = useState<AiChatMessageItem[]>([
    { role: 'assistant', content: WELCOME_MSG, timestamp: new Date().toISOString() },
  ]);
  const endRef = useRef<HTMLDivElement | null>(null);

  const speech = useSpeech(language);
  const roleKey = user?.role || 'public';
  const prompts = ROLE_PROMPTS[roleKey] || ROLE_PROMPTS.public;

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading, open]);

  useEffect(() => {
    if (!open || aiStatus !== 'unknown') return;
    apiRequest<{ status: string; key_present?: boolean }>('/ai/health', { timeoutMs: 12000 })
      .then((res) => {
        setAiStatus(res.status === 'configured' || res.key_present ? 'configured' : 'unconfigured');
      })
      .catch(() => {
        // Keep unknown so user can still submit & receive live error/retry UI
      });
  }, [open, aiStatus]);

  const sendMessage = async (rawText: string, viaVoice = false, isRetry = false) => {
    const trimmed = rawText.trim();
    if (!trimmed) {
      setInputNotice('Please enter a question before sending.');
      return;
    }
    if (trimmed.length > 1000) {
      setInputNotice('Message is too long (maximum 1000 characters). Please shorten it.');
      return;
    }
    if (loading) return;

    setInputNotice(null);
    const priorHistory = messages
      .filter((m) => m.content !== WELCOME_MSG && m.provider !== 'offline' && !m.errorType)
      .slice(-8)
      .map((m) => ({ role: m.role, content: m.content }));

    if (!isRetry) {
      const userMsg: AiChatMessageItem = {
        role: 'user',
        content: trimmed,
        timestamp: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, userMsg]);
      setInput('');
    }
    setLoading(true);

    try {
      const endpoint = viaVoice ? '/ai/voice-query' : '/ai/chat';
      const bodyPayload = viaVoice
        ? {
            transcript: trimmed,
            language,
            history: priorHistory,
          }
        : {
            message: trimmed,
            language,
            history: priorHistory,
          };

      const res = await apiRequest<{
        reply: string;
        provider: string;
        suggested_actions?: AiSuggestedAction[];
        disclaimer?: string | null;
        error_type?: string | null;
      }>(endpoint, {
        method: 'POST',
        timeoutMs: 25000,
        body: JSON.stringify(bodyPayload),
      });

      if (res.provider === 'unconfigured' || res.error_type === 'unconfigured') {
        setAiStatus('unconfigured');
      } else if (!res.error_type && res.provider === 'gemini') {
        setAiStatus('configured');
      }

      const botMsg: AiChatMessageItem = {
        role: 'assistant',
        content: res.reply,
        provider: res.provider,
        errorType: res.error_type || (res.provider === 'unconfigured' ? 'unconfigured' : null),
        retryText: res.error_type && res.error_type !== 'unconfigured' ? trimmed : undefined,
        retryViaVoice: viaVoice,
        suggested_actions: res.suggested_actions || [],
        disclaimer: res.disclaimer,
        timestamp: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, botMsg]);

      if ((viaVoice || voiceMode) && speech.isSynthesisSupported && !res.error_type) {
        speech.speak(res.reply);
      }
    } catch (err: any) {
      const fallbackText =
        err?.message ||
        'Could not reach the EcoTrace AI backend right now. All core EcoTrace dashboards, booking, and tracking pages remain fully usable.';
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: fallbackText,
          provider: 'offline',
          errorType: 'network_error',
          retryText: trimmed,
          retryViaVoice: viaVoice,
          disclaimer: 'AI request failed — click Retry to send again.',
          timestamp: new Date().toISOString(),
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const handleActionClick = (action: AiSuggestedAction) => {
    if (action.requires_confirmation || action.type === 'confirm_required') {
      setPendingConfirmAction(action);
      return;
    }
    navigate(action.target);
    setOpen(false);
  };

  const handleMicToggle = () => {
    if (speech.isListening) {
      speech.stopListening();
    } else {
      speech.startListening((transcript) => {
        sendMessage(transcript, true);
      });
    }
  };

  const clearConversation = () => {
    speech.stopSpeaking();
    setMessages([{ role: 'assistant', content: WELCOME_MSG, timestamp: new Date().toISOString() }]);
  };

  const lastAssistantText = [...messages].reverse().find((m) => m.role === 'assistant')?.content || '';

  return (
    <>
      {/* Floating launcher button */}
      {!open && (
        <button
          onClick={() => setOpen(true)}
          aria-label="Open EcoTrace AI Assistant"
          className="fixed bottom-5 right-5 z-40 w-14 h-14 rounded-full bg-eco-primary text-white shadow-soft hover:bg-eco-primary-hover flex items-center justify-center border-2 border-eco-lime transition-transform hover:scale-105"
        >
          <MessageCircle className="w-6 h-6" />
        </button>
      )}

      {/* Expandable chat window */}
      {open && (
        <section
          aria-label="EcoTrace AI Assistant"
          className="fixed bottom-4 right-4 z-50 w-[calc(100vw-2rem)] sm:w-[390px] h-[560px] max-h-[calc(100vh-2rem)] bg-white rounded-[18px] border border-eco-border shadow-soft flex flex-col overflow-hidden"
        >
          {/* Header */}
          <div className="bg-eco-dark text-white px-4 py-3.5 flex items-center justify-between gap-2">
            <div className="flex items-center gap-2.5 min-w-0">
              <div className="w-9 h-9 rounded-full bg-eco-lime text-eco-dark flex items-center justify-center shrink-0">
                <Bot className="w-5 h-5" />
              </div>
              <div className="min-w-0">
                <p className="text-sm font-bold truncate">EcoTrace AI Assistant</p>
                <p className="text-[11px] text-white/75 capitalize truncate">
                  Role: {roleKey} · Gemini-backed
                </p>
              </div>
            </div>
            <div className="flex items-center gap-1">
              <button
                onClick={clearConversation}
                aria-label="Clear conversation"
                title="Clear conversation"
                className="p-2 rounded-full hover:bg-white/10 text-white/80"
              >
                <Trash2 className="w-4 h-4" />
              </button>
              <button
                onClick={() => {
                  speech.stopSpeaking();
                  setOpen(false);
                }}
                aria-label="Close AI Assistant"
                className="p-2 rounded-full hover:bg-white/10 text-white"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>

          {/* Language & Voice Controls Bar */}
          <div className="px-3.5 py-2 bg-eco-bg border-b border-eco-border flex items-center justify-between gap-2 text-xs">
            <div className="flex items-center gap-1.5">
              <label htmlFor="ai-lang-select" className="font-semibold text-eco-muted">
                Lang:
              </label>
              <select
                id="ai-lang-select"
                value={language}
                onChange={(e) => setLanguage(e.target.value as 'en' | 'ta')}
                className="rounded-lg border border-eco-border bg-white px-2 py-1 text-xs font-semibold text-eco-dark"
              >
                <option value="en">English</option>
                <option value="ta">தமிழ் (Tamil)</option>
              </select>
            </div>

            <div className="flex items-center gap-1.5">
              <button
                onClick={() => setVoiceMode((v) => !v)}
                className={`px-2.5 py-1 rounded-full font-semibold border transition-colors ${
                  voiceMode
                    ? 'bg-eco-primary text-white border-eco-primary'
                    : 'bg-white text-eco-dark border-eco-border'
                }`}
              >
                Voice {voiceMode ? 'ON' : 'OFF'}
              </button>
              {speech.isSpeaking ? (
                <button
                  onClick={speech.stopSpeaking}
                  aria-label="Stop speaking"
                  className="p-1.5 rounded-full bg-eco-danger text-white"
                  title="Stop speaking"
                >
                  <Square className="w-3 h-3 fill-current" />
                </button>
              ) : (
                <button
                  onClick={() => lastAssistantText && speech.speak(lastAssistantText)}
                  aria-label="Replay last response"
                  className="p-1.5 rounded-full bg-white border border-eco-border text-eco-dark hover:bg-eco-bg"
                  title="Replay last response"
                >
                  <RotateCcw className="w-3 h-3" />
                </button>
              )}
            </div>
          </div>

          {/* Unconfigured server warning */}
          {aiStatus === 'unconfigured' && (
            <div className="px-3.5 py-2 text-[11px] font-medium bg-[#FFF7E6] text-eco-warning border-b border-[#F0D599]">
              Gemini API key is not yet configured on the backend server. Core EcoTrace workflows remain fully operational.
            </div>
          )}

          {/* Voice status / error feedback */}
          {(speech.isListening || speech.isSpeaking || speech.speechError) && (
            <div
              className={`px-3.5 py-1.5 text-xs font-medium flex items-center gap-2 border-b border-eco-border ${
                speech.speechError
                  ? 'bg-[#FDECEC] text-eco-danger'
                  : 'bg-[#EFFBD8] text-eco-dark'
              }`}
              role="status"
            >
              {speech.isListening && (
                <>
                  <span className="w-2 h-2 rounded-full bg-eco-danger animate-ping" />
                  <span>Listening ({language === 'ta' ? 'Tamil' : 'English'})...</span>
                </>
              )}
              {!speech.isListening && speech.isSpeaking && (
                <>
                  <Volume2 className="w-3.5 h-3.5 text-eco-primary" />
                  <span>Reading response aloud...</span>
                </>
              )}
              {speech.speechError && <span>{speech.speechError}</span>}
            </div>
          )}

          {/* Messages */}
          <div className="flex-1 overflow-y-auto p-4 space-y-3 bg-eco-bg/60">
            {messages.map((msg, i) => (
              <div
                key={`${msg.role}-${i}`}
                className={`flex flex-col ${msg.role === 'user' ? 'items-end' : 'items-start'}`}
              >
                <div
                  className={`max-w-[85%] rounded-[14px] px-3.5 py-2.5 text-sm leading-relaxed border ${
                    msg.role === 'user'
                      ? 'bg-eco-dark text-white border-eco-dark'
                      : msg.errorType
                      ? 'bg-[#FFF7E6] text-eco-dark border-[#F0D599]'
                      : 'bg-[#E5F7ED] text-eco-dark border-[#B7E4CC]'
                  }`}
                >
                  <p className="whitespace-pre-wrap">{msg.content}</p>
                  {msg.disclaimer && (
                    <p className="text-[10px] text-eco-muted mt-1.5 pt-1.5 border-t border-eco-border/60">
                      {msg.disclaimer}
                    </p>
                  )}
                  {msg.retryText && (
                    <button
                      type="button"
                      disabled={loading}
                      onClick={() => sendMessage(msg.retryText!, Boolean(msg.retryViaVoice), true)}
                      className="mt-2 inline-flex items-center gap-1 text-xs font-bold text-eco-primary hover:underline disabled:opacity-50"
                    >
                      <RotateCcw className="w-3 h-3" />
                      Retry
                    </button>
                  )}
                </div>

                {msg.suggested_actions && msg.suggested_actions.length > 0 && (
                  <div className="flex flex-wrap gap-1.5 mt-1.5">
                    {msg.suggested_actions.map((act, idx) => (
                      <button
                        key={idx}
                        onClick={() => handleActionClick(act)}
                        className={`text-xs font-semibold px-3 py-1 rounded-full border transition-colors ${
                          act.requires_confirmation
                            ? 'bg-[#FFF7E6] border-[#F0D599] text-eco-warning'
                            : 'bg-white border-eco-primary text-eco-primary hover:bg-eco-primary hover:text-white'
                        }`}
                      >
                        {act.label}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            ))}

            {loading && (
              <div className="flex items-center gap-2 text-xs text-eco-muted bg-white border border-eco-border rounded-full px-3 py-1.5 w-fit">
                <Loader2 className="w-3.5 h-3.5 animate-spin text-eco-primary" />
                <span>Thinking...</span>
              </div>
            )}
            <div ref={endRef} />
          </div>

          {/* Suggested Prompts */}
          {messages.length <= 2 && (
            <div className="px-3 py-2 border-t border-eco-border bg-white flex gap-1.5 overflow-x-auto">
              {prompts.map((p) => (
                <button
                  key={p}
                  onClick={() => sendMessage(p, false)}
                  className="text-[11px] font-semibold whitespace-nowrap px-3 py-1 rounded-full bg-eco-bg text-eco-dark border border-eco-border hover:border-eco-primary"
                >
                  {p}
                </button>
              ))}
            </div>
          )}

          {inputNotice && (
            <div className="px-3.5 py-1.5 text-xs font-medium text-eco-danger bg-[#FDECEC] border-t border-[#F2B8B5]" role="alert">
              {inputNotice}
            </div>
          )}

          {/* Input Bar */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendMessage(input, false);
            }}
            className="p-3 border-t border-eco-border bg-white flex items-center gap-2"
          >
            <button
              type="button"
              onClick={handleMicToggle}
              disabled={loading && !speech.isListening}
              aria-label={speech.isListening ? 'Stop microphone' : 'Start voice input'}
              title={
                speech.isRecognitionSupported
                  ? 'Speak your question'
                  : 'Browser speech recognition not supported'
              }
              className={`w-10 h-10 rounded-full flex items-center justify-center shrink-0 transition-colors disabled:opacity-50 ${
                speech.isListening
                  ? 'bg-eco-danger text-white animate-pulse'
                  : 'bg-eco-bg text-eco-dark hover:bg-eco-lime/40'
              }`}
            >
              {speech.isListening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
            </button>

            <input
              type="text"
              value={input}
              onChange={(e) => {
                setInput(e.target.value);
                if (inputNotice) setInputNotice(null);
              }}
              placeholder={language === 'ta' ? 'கேள்வியை தட்டச்சு செய்க...' : 'Ask EcoTrace AI...'}
              aria-label="Message EcoTrace AI Assistant"
              className="flex-1 h-10 px-3.5 rounded-full border border-eco-border text-sm text-eco-dark focus:border-eco-primary focus:outline-none"
            />

            <button
              type="submit"
              disabled={!input.trim() || loading}
              aria-label="Send message"
              className="w-10 h-10 rounded-full bg-eco-primary text-white flex items-center justify-center shrink-0 disabled:opacity-50 hover:bg-eco-primary-hover"
            >
              <Send className="w-4 h-4" />
            </button>
          </form>
        </section>
      )}

      <ConfirmationDialog
        open={Boolean(pendingConfirmAction)}
        title="Action requires your confirmation"
        description={`The assistant suggested navigating to "${pendingConfirmAction?.label}". EcoTrace AI cannot cancel pickups or change official records automatically. Continue to review manually?`}
        confirmLabel="Open page to review"
        onConfirm={() => {
          if (pendingConfirmAction) {
            navigate(pendingConfirmAction.target);
            setOpen(false);
          }
          setPendingConfirmAction(null);
        }}
        onCancel={() => setPendingConfirmAction(null)}
      />
    </>
  );
}
