import { Architecture } from "@/components/landing/Architecture";
import { Closing } from "@/components/landing/Closing";
import { FactsBand } from "@/components/landing/FactsBand";
import { Faq } from "@/components/landing/Faq";
import { Hero } from "@/components/landing/Hero";
import { HowItWorks } from "@/components/landing/HowItWorks";
import { ProductTour } from "@/components/landing/ProductTour";
import { Problems } from "@/components/landing/Problems";
import { Research } from "@/components/landing/Research";
import { Roles } from "@/components/landing/Roles";
import { SectionHead } from "@/components/landing/SectionHead";
import { Security } from "@/components/landing/Security";
import { TechMarquee } from "@/components/landing/TechMarquee";
import { WorkspaceSection } from "@/components/landing/WorkspaceSection";
import { ScrollReveal } from "@/components/motion/ScrollReveal";
import { facts } from "@/lib/facts";

export default function Home() {
  return (
    <>
      <Hero />
      <FactsBand facts={facts} />
      <TechMarquee />
      <HowItWorks />
      <Problems />
      <Architecture />
      <section id="product" aria-labelledby="product-title" className="py-28 md:py-36">
        <div className="container-page">
          <SectionHead
            id="product-title"
            title="How answers stay grounded"
            lead="Four short walk-throughs of retrieval, refusal, access and the audit chain. They run on sample data in your browser; the workspace itself uses the live backend."
          />
          <ProductTour facts={facts} />
        </div>
      </section>
      <Roles />
      <WorkspaceSection />
      <Research />
      <Security maxFileMb={facts.maxFileMb} />
      <Faq facts={facts} />
      <Closing />
      <ScrollReveal />
    </>
  );
}
