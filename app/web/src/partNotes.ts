import type { AssetManifest } from './api/contracts.generated';
import type { Language } from './copy';

type Part = AssetManifest['parts'][number] & {
  description_en?: string;
  description_ur?: string;
};

// Short captions for manifests that only supply labels.
const notes: Record<string, Record<string, [string, string]>> = {
  relay_4pin: {
    case: ['Protects the coil and moving contacts.', 'کوائل اور حرکت کرنے والے کانٹیکٹس کو محفوظ رکھتا ہے۔'],
    terminal_86: ['Connects one end of the coil to the control circuit.', 'کوائل کے ایک سرے کو کنٹرول سرکٹ سے جوڑتا ہے۔'],
    terminal_85: ['Provides the return path for the coil current.', 'کوائل کے کرنٹ کو واپسی کا راستہ دیتا ہے۔'],
    terminal_30: ['Brings battery power to the relay contacts.', 'بیٹری سے بجلی ریلے کے کانٹیکٹس تک پہنچاتا ہے۔'],
    terminal_87: ['Supplies power to the load when the contacts close.', 'کانٹیکٹس ملنے پر لوڈ کو بجلی دیتا ہے۔'],
    coil: ['Creates a magnetic field when current flows through it.', 'کرنٹ گزرنے پر مقناطیسی میدان بناتی ہے۔'],
    armature: ['Moves toward the magnet to close the contacts.', 'مقناطیس کی طرف کھنچ کر کانٹیکٹس کو ملاتا ہے۔'],
    contacts: ['Touch to let current flow to the load.', 'آپس میں مل کر کرنٹ کو لوڈ تک پہنچاتے ہیں۔'],
  },
  fuse_blade_std: {
    body: ['Holds the blades and protects the metal link.', 'بلیڈز کو تھامتا ہے اور دھاتی پٹی کو محفوظ رکھتا ہے۔'],
    blade_L: ['Connects one end of the link to the fuse socket.', 'دھاتی پٹی کے ایک سرے کو ساکٹ سے جوڑتا ہے۔'],
    blade_R: ['Connects the other end of the link to the socket.', 'دھاتی پٹی کے دوسرے سرے کو ساکٹ سے جوڑتا ہے۔'],
    element: ['Melts to open the circuit if excess current persists.', 'زیادہ کرنٹ جاری رہے تو پگھل کر سرکٹ توڑ دیتی ہے۔'],
  },
  battery_lead_acid: {
    case: ['Holds the cells and their internal parts in place.', 'سیل اور ان کے حصوں کو اپنی جگہ رکھتا ہے۔'],
    lid: ['Covers the cells at the top of the battery.', 'بیٹری کے سیل کو اوپر سے ڈھانپتا ہے۔'],
    positive_terminal: ['Connects the positive end of the battery to the circuit.', 'بیٹری کے مثبت سرے کو سرکٹ سے جوڑتا ہے۔'],
    negative_terminal: ['Connects the negative end of the battery to the circuit.', 'بیٹری کے منفی سرے کو سرکٹ سے جوڑتا ہے۔'],
    cell_partitions: ['Keep neighbouring cells separate.', 'ساتھ والے سیل کو ایک دوسرے سے الگ رکھتی ہیں۔'],
    positive_plates: ['Connect to the positive strap in each cell.', 'ہر سیل میں مثبت پٹی سے جڑی ہوتی ہیں۔'],
    negative_plates: ['Connect to the negative strap in each cell.', 'ہر سیل میں منفی پٹی سے جڑی ہوتی ہیں۔'],
    separators: ['Keep opposite plates apart while letting ions pass.', 'پلیٹوں کو الگ رکھتی ہیں اور آئنوں کو گزرنے دیتی ہیں۔'],
    intercell_connectors: ['Join the plates in groups and connect cells in series.', 'پلیٹوں کے گروپ بناتے ہیں اور سیل کو سیریز میں جوڑتے ہیں۔'],
  },
};

export function partCaption(asset: string, part: Part, language: Language) {
  const ur = language === 'ur';
  const label = ur ? part.label_ur : part.label_en;
  const pin = asset === 'relay_4pin' && /^terminal_(\d+)$/.exec(part.part_id);
  const name = pin ? label + ' · ' + pin[1] : label;
  const description = (ur ? part.description_ur : part.description_en)?.trim()
    || notes[asset]?.[part.part_id]?.[ur ? 1 : 0];
  return { name, description };
}
