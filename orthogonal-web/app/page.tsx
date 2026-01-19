import { Header } from "@/components/layout"
import { Hero, ProductShowcase, ComparisonTable, Manifesto, Footer } from "@/components/sections"

export default function Home() {
  return (
    <>
      <Header />
      <main>
        <Hero />
        <ProductShowcase />
        <ComparisonTable />
        <Manifesto />
      </main>
      <Footer />
    </>
  )
}
