
import { useEffect, useRef, useState } from 'react';
import { Bot, MessageCircle, RotateCcw, Send, X } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { API_URL } from '../utils';
import '../styles/Chatbot.css';

const BIENVENIDA = '¡Hola! Soy GridMind Assistant. Consulto predicciones ya guardadas (24 h y 7 días) y precios SPOT históricos de España. No genero nuevas predicciones.';
const EJEMPLOS = [
  '¿Qué precio estima Ridge para mañana?',
  '¿Qué día será más caro esta semana?',
  '¿Cuál fue el precio SPOT del 2026-05-29?'
];

export default function Chatbot() {
  const [open, setOpen] = useState(false);
  const [prompt, setPrompt] = useState('');
  const [messages, setMessages] = useState([{ role: 'bot', text: BIENVENIDA }]);
  const [busy, setBusy] = useState(false);
  const [configurado, setConfigurado] = useState(null);

  const sessionRef = useRef(null);
  const controllerRef = useRef(null);
  const bottom = useRef(null);

  useEffect(() => {
    if (open) bottom.current?.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  }, [messages, open, busy]);

  useEffect(() => () => controllerRef.current?.abort(), []);

  useEffect(() => {
    if (!open) return;

    const controller = new AbortController();

    fetch(`${API_URL}/agente/estado`, { signal: controller.signal })
      .then(async response => {
        if (!response.ok) throw new Error('API no disponible');
        return response.json();
      })
      .then(data => setConfigurado(Boolean(data.configurado)))
      .catch(() => {
        if (!controller.signal.aborted) setConfigurado(false);
      });

    return () => controller.abort();
  }, [open]);

  async function send(event) {
    event.preventDefault();

    const q = prompt.trim();
    if (!q || busy) return;

    setPrompt('');
    setMessages(old => [...old, { role: 'user', text: q }]);
    setBusy(true);

    const controller = new AbortController();
    controllerRef.current = controller;

    const timeout = setTimeout(() => controller.abort(), 55000);

    try {
      const response = await fetch(`${API_URL}/agente/preguntar`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        signal: controller.signal,
        body: JSON.stringify({
          pregunta: q,
          sesion: sessionRef.current
        })
      });

      const body = await response.json().catch(() => null);

      if (!response.ok) {
        throw new Error(
          typeof body?.detail === 'string'
            ? body.detail
            : `Error HTTP ${response.status}`
        );
      }

      sessionRef.current = body.sesion;

      setMessages(old => [
        ...old,
        {
          role: 'bot',
          text: body.respuesta || 'El asistente no devolvió texto.',
          fuentes: Array.isArray(body.fuentes) ? body.fuentes : []
        }
      ]);
    } catch (error) {
      setMessages(old => [
        ...old,
        {
          role: 'bot',
          text: error.name === 'AbortError'
            ? 'La consulta ha tardado demasiado. Inténtalo otra vez.'
            : (error.message || 'No se pudo consultar la API.')
        }
      ]);
    } finally {
      clearTimeout(timeout);
      controllerRef.current = null;
      setBusy(false);
    }
  }

  function nuevaConversacion() {
    if (busy) return;

    sessionRef.current = null;
    setMessages([{ role: 'bot', text: BIENVENIDA }]);
    setPrompt('');
  }

  return (
    <div className="gm-chat-dock">
      {open && (
        <section className="gm-chat-window" role="dialog" aria-label="Asistente GridMind">
          <header className="gm-chat-head">
            <span className="gm-chat-avatar">
              <Bot size={21} />
            </span>

            <div className="gm-chat-title">
              <strong>GridMind Assistant</strong>
              <small>
                {configurado === true
                  ? 'Gemini · datos de GridMind'
                  : configurado === false
                    ? 'Agente no configurado / API no disponible'
                    : 'Comprobando conexión…'}
              </small>
            </div>

            <button type="button" className="gm-chat-reset" aria-label="Nueva conversación" title="Nueva conversación" disabled={busy} onClick={nuevaConversacion}>
              <RotateCcw size={17} />
            </button>

            <button type="button" className="gm-chat-close" aria-label="Cerrar chat" onClick={() => setOpen(false)}>
              <X size={19} />
            </button>
          </header>

          <div className="gm-chat-messages" role="log" aria-live="polite" aria-relevant="additions">
            {messages.map((m, i) => (
              <div key={`${m.role}-${i}`} className={`gm-chat-message ${m.role}`}>
                {m.role === 'bot' ? (
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>
                    {m.text}
                  </ReactMarkdown>
                ) : (
                  <span>{m.text}</span>
                )}

                {m.fuentes?.length > 0 && (
                  <div className="gm-chat-sources">
                    <strong>Fuentes consultadas</strong>
                    {m.fuentes.map((fuente, j) => (
                      <small key={j}>{fuente}</small>
                    ))}
                  </div>
                )}
              </div>
            ))}

            {busy && (
              <p className="gm-chat-working" role="status">
                Consultando fuentes…
              </p>
            )}

            {messages.length === 1 && (
              <div className="gm-chat-examples">
                {EJEMPLOS.map(ejemplo => (
                  <button key={ejemplo} type="button" onClick={() => setPrompt(ejemplo)}>
                    {ejemplo}
                  </button>
                ))}
              </div>
            )}

            <span ref={bottom} />
          </div>

          <form className="gm-chat-form" onSubmit={send}>
            <input
              aria-label="Escribe tu pregunta"
              placeholder="Pregunta por precios o predicciones…"
              value={prompt}
              maxLength={600}
              disabled={busy}
              onChange={e => setPrompt(e.target.value)}
            />
            <button type="submit" disabled={busy || !prompt.trim()} aria-label="Enviar">
              <Send size={18} />
            </button>
          </form>

          <small className="gm-chat-disclaimer">
            Predicciones experimentales; no equivalen a precios reales ni a la factura eléctrica.
          </small>
        </section>
      )}

      <button type="button" className="gm-chat-trigger" onClick={() => setOpen(v => !v)} aria-label={open ? 'Cerrar asistente' : 'Abrir asistente'}>
        {open ? <X size={23} /> : <MessageCircle size={23} />}
        <span>Asistente IA</span>
      </button>
    </div>
  );
}
