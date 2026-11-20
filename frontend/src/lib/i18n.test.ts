import { describe, expect, it } from "vitest";

import bn from "@/messages/bn.json";
import en from "@/messages/en.json";
import hi from "@/messages/hi.json";

type Messages = Record<string, unknown>;

const LOCALES: Record<string, Messages> = { en, hi, bn };

function flatten(messages: Messages, prefix = ""): string[] {
  const keys: string[] = [];
  for (const [key, value] of Object.entries(messages)) {
    const path = prefix ? `${prefix}.${key}` : key;
    if (value && typeof value === "object" && !Array.isArray(value)) {
      keys.push(...flatten(value as Messages, path));
    } else {
      keys.push(path);
    }
  }
  return keys.sort();
}

describe("i18n message parity", () => {
  const englishKeys = flatten(en as Messages);

  it("has a substantial English catalogue", () => {
    expect(englishKeys.length).toBeGreaterThan(200);
  });

  for (const [code, messages] of Object.entries(LOCALES)) {
    if (code === "en") continue;
    it(`${code} has every English key and no extras`, () => {
      const keys = flatten(messages as Messages);
      const missing = englishKeys.filter((key) => !keys.includes(key));
      const extra = keys.filter((key) => !englishKeys.includes(key));
      // Fails CI when a key exists in English but not in another language.
      expect(missing, `missing keys in ${code}`).toEqual([]);
      // Fails CI when a translation uses a key that English does not define.
      expect(extra, `extra keys in ${code}`).toEqual([]);
    });

    it(`${code} has no empty strings and the same placeholders`, () => {
      const english = JSON.parse(JSON.stringify(en)) as Messages;
      const walk = (base: Messages, other: Messages, path: string) => {
        for (const [key, value] of Object.entries(base)) {
          const here = path ? `${path}.${key}` : key;
          const translated = other[key] as unknown;
          if (value && typeof value === "object") {
            walk(value as Messages, translated as Messages, here);
            continue;
          }
          expect(typeof translated, `${code}:${here}`).toBe("string");
          expect((translated as string).trim().length, `${code}:${here} is empty`).toBeGreaterThan(
            0,
          );
          const expected = ((value as string).match(/\{\w+\}/g) ?? []).sort();
          const actual = ((translated as string).match(/\{\w+\}/g) ?? []).sort();
          expect(actual, `${code}:${here} placeholders`).toEqual(expected);
        }
      };
      walk(english, messages as Messages, "");
    });
  }

  // A translation file decoded with the wrong encoding turns UTF-8 Bengali into
  // strings like "à¦†à¦ªà¦¨à¦¾à¦°". That shipped once and every Bengali screen was
  // unreadable, so it is a test now rather than a code review note.
  it("has no mojibake in any locale", () => {
    const MOJIBAKE = /[ÃÂ]|à[¦§]|â€/;
    for (const [code, messages] of Object.entries(LOCALES)) {
      const flat = flatten(messages as Messages);
      const bad = flat.filter((key) => {
        const value = key.split(".").reduce<unknown>((node, part) => {
          return (node as Record<string, unknown> | undefined)?.[part];
        }, messages);
        return typeof value === "string" && MOJIBAKE.test(value);
      });
      expect(bad, `${code} has mojibake strings`).toEqual([]);
    }
  });

  it("keeps real Bengali script in bn, not a Latin transliteration", () => {
    const bengali = JSON.stringify(bn.phase2);
    expect((bengali.match(/[\u0980-\u09FF]/g) ?? []).length).toBeGreaterThan(100);
  });
});
