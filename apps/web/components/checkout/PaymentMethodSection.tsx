import { Landmark } from "lucide-react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { brand } from "@/lib/brand";

/** Bank transfer is the only way to pay, so this explains it instead of offering a choice. */
export function PaymentMethodSection() {
  return (
    <section aria-labelledby="payment-heading" className="space-y-4 border-t pt-8">
      <h2 id="payment-heading" className="text-h3">
        Payment
      </h2>
      <p className="flex items-center gap-2 font-medium">
        <Landmark aria-hidden className="h-4 w-4 text-gold-ink" />
        Bank Transfer
      </p>
      <Alert variant="info">
        <Landmark aria-hidden className="h-4 w-4" />
        <AlertTitle>Bank transfer details</AlertTitle>
        <AlertDescription>
          <p>Account: {brand.bankAccountName}</p>
          <p className="font-mono">IBAN: {process.env.NEXT_PUBLIC_BANK_IBAN ?? "—"}</p>
          <p className="mt-1">
            After placing your order, transfer the total and upload your receipt on the confirmation page.
          </p>
        </AlertDescription>
      </Alert>
    </section>
  );
}
