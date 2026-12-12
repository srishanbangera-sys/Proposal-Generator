import { useRef } from "react";
import { Wordmark } from "./ProposalWorkspace.jsx";
import workspace from "../assets/proposal-workspace.webp";

const workflow = [
  ["brief", "Build your brief", "Set the objective, choose a service and map out delivery milestones."],
  ["estimate", "Compare the estimate", "Explore package pricing and adjust quantities to fit your budget."],
  ["approval", "Get the approved PDF", "Review agency feedback and download the final, itemized quote."],
];

export default function LandingPage({ onSignIn }) {
  const preview = useRef(null);
  return (
    <div className="auraa-app aa-public">
      <header className="aa-header aa-masthead">
        <Wordmark />
        <nav aria-label="Public navigation">
          <a href="#workflow">How it works</a>
          <button className="aa-btn aa-btn-ghost" onClick={onSignIn}>Sign in</button>
        </nav>
      </header>
      <main className="aa-landing">
        <section className="aa-hero">
          <div className="aa-hero-copy">
            <h1>Your brief.<br />Your budget.<br /><em>Your proposal.</em></h1>
            <p>Plan your next project with Auraa Media. Shape the scope, see exactly what it costs and take your proposal through approval.</p>
            <button className="aa-btn aa-btn-primary" onClick={onSignIn}>Open proposal studio <span className="aa-arrow" aria-hidden="true" /></button>
          </div>
          <figure className="aa-product-shot">
            <div className="aa-folio-stack" aria-hidden="true">
              <div className="aa-folio-back" />
              <div className="aa-folio">
                <span className="aa-folio-imprint">Auraa Media</span>
                <div className="aa-orbit" />
                <strong>Social media<br />proposal.</strong>
                <span className="aa-folio-client">Coastline Studio</span>
              </div>
            </div>
            <figcaption>
              <span>Sample proposal</span>
              <button className="aa-preview-trigger" onClick={() => preview.current.showModal()}>See workspace <span className="aa-arrow" aria-hidden="true" /></button>
            </figcaption>
          </figure>
          <dialog className="aa-workspace-dialog" ref={preview} aria-labelledby="workspace-title">
            <header>
              <h2 id="workspace-title">Inside the proposal studio</h2>
              <button type="button" className="aa-btn aa-btn-ghost" onClick={() => preview.current.close()}>Close</button>
            </header>
            <img src={workspace} alt="Example project brief with a ₹15,000 budget, a ₹14,000 estimate and ₹1,000 remaining" />
          </dialog>
        </section>
        <section id="workflow" className="aa-workflow">
          <h2>How proposals work</h2>
          <div className="aa-workflow-cards">
            {workflow.map(([type, title, description]) => (
              <article key={type}>
                <span className={'aa-service-icon aa-icon-' + type} aria-hidden="true" />
                <h3>{title}</h3><p>{description}</p>
              </article>
            ))}
          </div>
        </section>
      </main>
    </div>
  );
}
