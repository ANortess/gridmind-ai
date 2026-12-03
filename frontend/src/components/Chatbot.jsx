import { useEffect, useRef, useState } from 'react';
import { Bot, MessageCircle, Send, X } from 'lucide-react';
import '../styles/Chatbot.css';

function responder(pregunta) {
  const s = pregunta.toLowerCase();
  if (s.includes('geo') || s.includes('zona')) return 'Geo ID identifica un ámbito de e·sios. En «Explorar datos» se explica y se muestran los ámbitos disponibles.';
  if (s.includes('pipeline') || s.includes('actualiz')) return 'En «Predicciones» encontrarás «Actualizar datos» y la última ejecución registrada por la API.';
  if (s.includes('semana') || s.includes('siete') || s.includes('7 día')) return 'La previsión semanal muestra 168 horas de siete modelos Ridge. Puedes seleccionar una fecha concreta.';
  if (s.includes('mañana') || s.includes('manana')) return 'En «Predicciones» puedes solicitar el pronóstico de mañana: 24 horas mediante Ridge Regression.';
  if (s.includes('dato') || s.includes('indicador')) return '«Explorar datos» tiene 12 indicadores con sus explicaciones, geografía, fechas y mediciones.';
  if (s.includes('precio') || s.includes('spot')) return 'En «Inicio» puedes consultar el precio SPOT histórico y en «Análisis» sus tendencias. El precio mayorista no equivale a la factura doméstica.';
  return 'Soy una demo de ayuda local, no una IA conectada. Puedo orientarte sobre precios, datos, zonas, predicciones y actualizaciones.';
}

export default function Chatbot() {
  const [open, setOpen] = useState(false);
  const [prompt, setPrompt] = useState('');
  const [messages, setMessages] = useState([{ role: 'bot', text: '¡Hola! Soy GridMind Assistant, de momento en modo demostración. ¿Qué quieres consultar?' }]);
  const bottom = useRef(null);
  useEffect(() => { if (open) bottom.current?.scrollIntoView({ block: 'nearest' }); }, [messages, open]);

  function send(event) {
    event.preventDefault();
    const q = prompt.trim();
    if (!q) return;
    setMessages(old => [...old, { role: 'user', text: q }, { role: 'bot', text: responder(q) }]);
    setPrompt('');
  }

  return <div className="gm-chat-dock">
    {open && <div className="gm-chat-window" role="dialog" aria-label="Asistente GridMind">
      <header className="gm-chat-head"><span className="gm-chat-avatar"><Bot size={21} /></span><div><strong>GridMind Assistant</strong><small>Demo local · sin modelo IA conectado</small></div><button type="button" aria-label="Cerrar chat" className="gm-chat-close" onClick={() => setOpen(false)}><X size={19} /></button></header>
      <div className="gm-chat-messages" aria-live="polite">{messages.map((m, i) => <p key={`${m.role}-${i}`} className={`gm-chat-message ${m.role}`}>{m.text}</p>)}<span ref={bottom} /></div>
      <form className="gm-chat-form" onSubmit={send}><input aria-label="Escribe tu mensaje" placeholder="Pregunta por GridMind..." value={prompt} onChange={e => setPrompt(e.target.value)} /><button type="submit" disabled={!prompt.trim()} aria-label="Enviar"><Send size={18} /></button></form>
    </div>}
    <button type="button" className="gm-chat-trigger" onClick={() => setOpen(v => !v)} aria-label={open ? 'Cerrar asistente' : 'Abrir asistente'}>{open ? <X size={23} /> : <MessageCircle size={23} />}<span>Asistente</span></button>
  </div>;
}
