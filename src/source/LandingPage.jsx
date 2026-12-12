import { Wordmark } from "./ProposalWorkspace.jsx";
import workspace from "../assets/proposal-workspace.webp";

export default function LandingPage({ onSignIn }) {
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
            <h1>Create your next <em>client proposal.</em></h1>
            <p>Choose your services, compare scope with your budget and work directly with Auraa Media on the final quote.</p>
            <button className="aa-btn aa-btn-primary" onClick={onSignIn}>Open proposal studio <span aria-hidden="true">→</span></button>
          </div>
          <figure className="aa-product-shot">
            <figcaption><Wordmark /><span>Proposal studio</span></figcaption>
            <img src={workspace} alt="Customer workspace with project details beside an itemized estimate" />
          </figure>
        </section>
        <section id="workflow" className="aa-workflow">
          <h2>How proposals work</h2>
          <div className="aa-workflow-cards">
            <article><h3>Build your brief</h3><p>Choose a service and set the objective, budget and delivery milestones.</p></article>
            <article><h3>Compare the estimate</h3><p>See which package fits, adjust quantities and check what each deliverable costs.</p></article>
            <article><h3>Get the approved PDF</h3><p>Submit for agency review, respond to feedback and download your final quote.</p></article>
          </div>
        </section>
      </main>
    </div>
  );
}
