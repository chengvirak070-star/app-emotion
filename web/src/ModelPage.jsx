import { useEffect, useState } from "react";
import { api, COLORS, withAuth } from "./api.js";
import { EmotionIcon } from "./icons.jsx";

const pct = (v) => (v == null ? "—" : `${(v * 100).toFixed(1)}%`);

export default function ModelPage({ active }) {
  const [info, setInfo] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (active && !info) api.model().then(setInfo).catch((e) => setError(e.message));
  }, [active]);

  const m = info?.metrics;

  return (
    <div className="page">
      <header className="head">
        <div>
          <h1 className="title">Model</h1>
          <p className="subtitle">Your CNN trained on FER-2013</p>
        </div>
      </header>

      {error && <div className="notice error">{error}</div>}
      {info && !m && (
        <div className="notice">
          Put <code>metrics.json</code> and <code>confusion_matrix.png</code> from the Colab notebook in{" "}
          <code>models/</code> to see results here.
        </div>
      )}

      {m && (
        <>
          <div className="tiles">
            <div className="tile hero">
              <div className="tile-cap">Test accuracy</div>
              <div className="tile-num">{pct(m.test_accuracy)}</div>
              <div className="tile-foot">{m.test_accuracy >= 0.65 ? "✓ above 65% target" : "below 65% target"}</div>
            </div>
            {m.deepface_accuracy != null && (
              <div className="tile">
                <div className="tile-cap">vs DeepFace</div>
                <div className="vs">
                  <div>
                    <div className="tile-num sm">{pct(m.own_on_deepface_subset)}</div>
                    <div className="tile-foot">your CNN</div>
                  </div>
                  <div>
                    <div className="tile-num sm muted">{pct(m.deepface_accuracy)}</div>
                    <div className="tile-foot">DeepFace</div>
                  </div>
                </div>
                <div className="tile-foot">same {m.deepface_n} test images</div>
              </div>
            )}
          </div>

          <section className="card">
            <div className="card-row">
              <div className="card-title">How well each emotion is recognised</div>
            </div>
            <div className="em-list">
              {[...info.classes]
                .filter((c) => m.report?.[c])
                .sort((a, b) => m.report[b]["f1-score"] - m.report[a]["f1-score"])
                .map((c) => {
                  const r = m.report[c];
                  const f1 = r["f1-score"] * 100;
                  return (
                    <div className="em-row" key={c}>
                      <div className="em-top">
                        <span className="em-name">
                          <EmotionIcon emotion={c} size={20} /> {c}
                        </span>
                        <span className="em-score" style={{ color: COLORS[c] }}>
                          {f1.toFixed(0)}%
                        </span>
                      </div>
                      <div className="em-track">
                        <div className="em-fill" style={{ width: `${f1}%`, background: COLORS[c] }} />
                      </div>
                      <div className="em-sub">
                        Precision {(r.precision * 100).toFixed(0)}% · Recall {(r.recall * 100).toFixed(0)}% ·{" "}
                        {r.support} test images
                      </div>
                    </div>
                  );
                })}
            </div>
            <p className="fine">
              Score = F1, the balance of precision (when it says “Happy”, how often it's right) and recall (how many
              real “Happy” faces it finds).
              {m.report?.["macro avg"] && ` Average over all 5: ${(m.report["macro avg"]["f1-score"] * 100).toFixed(0)}%.`}
            </p>
          </section>

          {info.has_confusion_matrix && (
            <section className="card">
              <div className="card-title">Confusion matrix</div>
              <img className="cm" src={withAuth("/api/model/confusion_matrix.png")} alt="Confusion matrix" />
            </section>
          )}
        </>
      )}

      <p className="fine">
        This app reads facial <b>expressions</b>, not true inner feelings. A smile can be polite and a neutral face can
        hide stress. Accuracy drops with poor lighting, glare, side-facing heads and hands over the face.
      </p>
    </div>
  );
}
