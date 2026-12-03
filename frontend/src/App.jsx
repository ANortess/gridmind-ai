
import { useState } from "react";

import Sidebar from "./components/Sidebar";
import Chatbot from "./components/Chatbot";

import Inicio from "./pages/Inicio";
import Analisis from "./pages/Analisis";
import Datos from "./pages/Datos";
import Predicciones from "./pages/Predicciones";
import Geografia from "./pages/Geografia";

import "./App.css";

const TITULOS = {
  inicio: "Inicio",
  analisis: "Análisis energético",
  datos: "Explorar datos",
  geografia: "Geografía energética",
  predicciones: "Predicciones",
};

export default function App() {
  const [page, setPage] = useState("inicio");

  return (
    <div className="gm-shell">
      <Sidebar
        page={page}
        onPageChange={setPage}
      />

      <main className="gm-main" id="contenido">
        {page !== "inicio" && (
          <header className="gm-page-header">
            <div>
              <span className="gm-eyebrow">
                GRIDMIND AI / {TITULOS[page]?.toUpperCase()}
              </span>
              <h1>{TITULOS[page]}</h1>
            </div>

            <span className="gm-local-tag">
              Datos e·sios · Plataforma local
            </span>
          </header>
        )}

        {page === "inicio" && (
          <Inicio onNavigate={setPage} />
        )}

        {page === "analisis" && <Analisis />}

        {page === "datos" && <Datos />}

        {page === "geografia" && <Geografia />}

        {page === "predicciones" && <Predicciones />}

        <footer className="gm-footer">
          GridMind AI · Trabajo Fin de Máster · e·sios /
          Red Eléctrica · Los gráficos indican su zona horaria
        </footer>
      </main>

      <Chatbot />
    </div>
  );
}
