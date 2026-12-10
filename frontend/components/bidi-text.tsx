import { Fragment } from "react";

const ARABIC = /[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]/;
// A Latin run: from a Latin letter to the last Latin letter or digit, with the spaces and punctuation inside it
// ("Salam, bonjour", "the phone number on file", "ZenBook 14 laptop", "t'vérifier le numéro"). Punctuation
// inside must stay in the run: two isolated runs with a comma between them would swap places in an RTL line.
const LATIN_RUN = /([A-Za-zÀ-ÿƐɛŠšĦħ][A-Za-zÀ-ÿƐɛŠšĦħ0-9'’\-,.:;!?() ]*[A-Za-zÀ-ÿƐɛŠšĦħ0-9]|[A-Za-zÀ-ÿƐɛŠšĦħ])/g;

/** Right to left as soon as a line has Arabic letters, even when it starts with a French or English word
 * ("auto" would take the first letter and flip the line to LTR). */
export const textDir = (text: string): "rtl" | "ltr" => (ARABIC.test(text) ? "rtl" : "ltr");

/** Code-switched Darija shown in the right order: the line is RTL, and each Latin run is isolated (<bdi>), so
 * its words stay together and its punctuation does not jump to the other end. */
export function BidiText({ text }: { text: string }) {
  if (textDir(text) === "ltr") return <>{text}</>;
  return (
    <>
      {text.split(LATIN_RUN).map((part, i) =>
        i % 2 ? (
          <bdi key={i} dir="ltr">
            {part}
          </bdi>
        ) : (
          <Fragment key={i}>{part}</Fragment>
        ),
      )}
    </>
  );
}
