import type { Locale } from "./i18n";

/** Terms, Privacy and "For brands" copy. Keep it true to what the code does: if a feature
 *  changes what is collected or shared, update the privacy text in the same change. */

export interface LegalSection {
  title: string;
  body: string[];
}

export interface LegalPage {
  title: string;
  intro: string;
  updated: string;
  sections: LegalSection[];
}

const UPDATED = "2026-11-30";

const privacyEn: LegalPage = {
  title: "Privacy",
  intro: "Wardrobe helps you find fashion from Egyptian brands. You can browse without an account. This page explains exactly what we keep and why.",
  updated: `Last updated ${UPDATED}`,
  sections: [
    {
      title: "Search by photo",
      body: [
        "The photo you upload is used only to find similar pieces, and is then discarded. We don't store it.",
      ],
    },
    {
      title: "“View at store” clicks",
      body: [
        "When you open a product at the brand's store, we record which product, which Wardrobe page you came from, the time, and the referring page. This record does not contain your name or your IP address.",
        "Store links carry tags such as utm_source=wardrobe, so the brand knows the visit came from Wardrobe.",
        "We use these counts to improve the site and to show each brand how many visits we sent it.",
      ],
    },
    {
      title: "Saved on your device only",
      body: [
        "Your Fit ID measurements and your cart are saved in your browser on this device. They are not sent to us until you place an order.",
      ],
    },
    {
      title: "Orders placed on Wardrobe",
      body: [
        "To deliver an order we need your name, phone, city and address (email and notes are optional). We share these with the brand that ships your order, and keep them to handle questions, returns and our records.",
        "Card payments are handled by Paymob. Your card details go to Paymob and are never stored by Wardrobe.",
      ],
    },
    {
      title: "Messages you send us",
      body: ["When you use a contact form we keep your name, email, brand name (if any) and message, to reply to you."],
    },
    {
      title: "Cookies and technical data",
      body: [
        "Wardrobe uses no advertising or tracking cookies. Only staff who sign in to the admin dashboard get a session cookie.",
        "Like any website, our server may keep short-lived technical logs (such as IP address and browser) to keep the site secure.",
      ],
    },
    {
      title: "Your choices",
      body: [
        "To correct or delete information about you, use “Corrections & removal” in the footer and tell us what you'd like changed.",
      ],
    },
  ],
};

const privacyAr: LegalPage = {
  title: "الخصوصية",
  intro: "دولاب بيساعدك تلاقي لبس من براندات مصرية. تقدر تتصفح من غير حساب. الصفحة دي بتوضح بالظبط إيه اللي بنحتفظ بيه وليه.",
  updated: `آخر تحديث ${UPDATED}`,
  sections: [
    {
      title: "البحث بالصورة",
      body: ["الصورة اللي بترفعها بتُستخدم بس عشان نلاقي قطع شبهها، وبعدها بتتشال. مش بنحفظها."],
    },
    {
      title: "الضغط على «اعرض في المتجر»",
      body: [
        "لما تفتح منتج في متجر البراند، بنسجّل المنتج، والصفحة اللي جيت منها على دولاب، والوقت، والصفحة اللي كنت فيها قبلها. التسجيل ده مافيهوش اسمك ولا عنوان الـ IP بتاعك.",
        "روابط المتاجر فيها علامات زي utm_source=wardrobe، عشان البراند يعرف إن الزيارة جاية من دولاب.",
        "بنستخدم الأرقام دي عشان نحسّن الموقع، وعشان نوري كل براند عدد الزيارات اللي بعتناها له.",
      ],
    },
    {
      title: "حاجات بتتحفظ على جهازك بس",
      body: ["مقاساتك في «مقاسي» والسلة بيتحفظوا في المتصفح على الجهاز ده. مش بيتبعتولنا غير لما تعمل أوردر."],
    },
    {
      title: "الأوردرات من خلال دولاب",
      body: [
        "عشان الأوردر يوصلك محتاجين اسمك وتليفونك والمدينة والعنوان (الإيميل والملاحظات اختياري). بنبعت البيانات دي للبراند اللي هيشحن الأوردر، وبنحتفظ بيها عشان الأسئلة والاسترجاع وسجلاتنا.",
        "الدفع بالكارت بيتم عن طريق Paymob. بيانات الكارت بتروح لـ Paymob ومش بتتحفظ عند دولاب خالص.",
      ],
    },
    {
      title: "الرسايل اللي بتبعتهالنا",
      body: ["لما تستخدم فورم التواصل بنحتفظ باسمك وإيميلك واسم البراند (لو فيه) والرسالة، عشان نرد عليك."],
    },
    {
      title: "الكوكيز والبيانات التقنية",
      body: [
        "دولاب مش بيستخدم أي كوكيز إعلانات أو تتبع. الكوكي الوحيد بيتعمل للموظفين اللي بيدخلوا لوحة التحكم.",
        "زي أي موقع، السيرفر ممكن يحتفظ بسجلات تقنية لفترة قصيرة (زي عنوان الـ IP ونوع المتصفح) عشان أمان الموقع.",
      ],
    },
    {
      title: "حقك",
      body: ["لو عايز تصحح أو تمسح أي بيانات تخصك، استخدم «تصحيح أو حذف» في آخر الصفحة وقولنا عايز تغيّر إيه."],
    },
  ],
};

const termsEn: LegalPage = {
  title: "Terms of use",
  intro: "By using Wardrobe you agree to these terms. They are short on purpose.",
  updated: `Last updated ${UPDATED}`,
  sections: [
    {
      title: "What Wardrobe is",
      body: [
        "Wardrobe gathers products from fashion brands in one place so you can search, compare and find them. Most purchases happen on the brand's own store, under that store's terms.",
        "When a product can be bought on Wardrobe, the order is sent to the brand, which prepares and ships it. The brand's return and exchange policy applies.",
      ],
    },
    {
      title: "Prices and availability",
      body: [
        "Prices, sizes and stock come from the brands' stores and can change at any time. We show when each price was last checked; a price older than that window is shown as “last seen”, not as current.",
        "The price and stock on the brand's store at the moment you buy are the ones that count.",
      ],
    },
    {
      title: "Sponsored placements and codes",
      body: [
        "Some brands pay for a featured position. Paid positions are always labelled “Sponsored”. Search results and normal listings are not sold.",
        "Discount codes shown on Wardrobe are offered by the brand and work on the brand's store under the brand's conditions.",
      ],
    },
    {
      title: "Content",
      body: [
        "Product names, photos and descriptions belong to their brands. Wardrobe shows them to send shoppers to the brand. A brand can ask us to correct or remove its content at any time.",
      ],
    },
    {
      title: "Fair use",
      body: [
        "Please don't misuse the site: no automated bulk copying, attempts to break security, or sending false requests.",
      ],
    },
    {
      title: "Responsibility",
      body: [
        "We work to keep information accurate, but Wardrobe is provided as it is. We are not responsible for a brand's products, delivery or service on its own store.",
      ],
    },
    {
      title: "Changes and contact",
      body: ["We may update these terms; the date above shows the latest version. For any question, use “Contact us” in the footer."],
    },
  ],
};

const termsAr: LegalPage = {
  title: "شروط الاستخدام",
  intro: "باستخدامك لدولاب إنت موافق على الشروط دي. خليناها قصيرة عن قصد.",
  updated: `آخر تحديث ${UPDATED}`,
  sections: [
    {
      title: "دولاب إيه",
      body: [
        "دولاب بيجمع منتجات براندات الأزياء في مكان واحد عشان تدوّر وتقارن وتلاقي اللي عايزه. أغلب الشراء بيتم في متجر البراند نفسه، وبشروط المتجر ده.",
        "لما يكون المنتج متاح للشراء من دولاب، الأوردر بيتبعت للبراند، وهو اللي بيجهّزه ويشحنه، وسياسة الاسترجاع والاستبدال بتاعته هي اللي بتتطبق.",
      ],
    },
    {
      title: "الأسعار والتوفر",
      body: [
        "الأسعار والمقاسات والمخزون جايين من متاجر البراندات وممكن يتغيروا في أي وقت. بنكتب آخر مرة اتأكدنا فيها من كل سعر، والسعر القديم بيظهر على إنه «آخر سعر ظاهر» مش سعر حالي.",
        "السعر والمخزون اللي في متجر البراند وقت الشراء هما اللي بيتحسبوا.",
      ],
    },
    {
      title: "الأماكن المموّلة والأكواد",
      body: [
        "بعض البراندات بتدفع عشان تظهر في أماكن مميزة. أي مكان مدفوع مكتوب عليه دايمًا «مُموّل». نتايج البحث والقوائم العادية مش بتتباع.",
        "أكواد الخصم اللي على دولاب مقدمة من البراند، وبتشتغل في متجر البراند بشروطه.",
      ],
    },
    {
      title: "المحتوى",
      body: [
        "أسماء المنتجات وصورها ووصفها ملك البراندات. دولاب بيعرضها عشان يودّي العملاء للبراند. أي براند يقدر يطلب تصحيح أو شيل المحتوى بتاعه في أي وقت.",
      ],
    },
    {
      title: "الاستخدام العادل",
      body: ["من فضلك ماتسيئش استخدام الموقع: ممنوع النسخ الأوتوماتيك بالجملة، أو محاولة اختراق الحماية، أو إرسال طلبات كاذبة."],
    },
    {
      title: "المسؤولية",
      body: [
        "بنحاول المعلومات تكون مظبوطة، بس دولاب متاح زي ما هو. مش مسؤولين عن منتجات البراند أو التوصيل أو الخدمة في متجره.",
      ],
    },
    {
      title: "التعديلات والتواصل",
      body: ["ممكن نحدّث الشروط دي، والتاريخ اللي فوق بيوضح آخر نسخة. لأي سؤال استخدم «تواصل معانا» في آخر الصفحة."],
    },
  ],
};

export function legal(locale: Locale, page: "privacy" | "terms"): LegalPage {
  if (page === "privacy") return locale === "ar" ? privacyAr : privacyEn;
  return locale === "ar" ? termsAr : termsEn;
}

const brandsEn = {
  title: "List your brand on Wardrobe",
  intro:
    "Wardrobe brings shoppers looking for Egyptian fashion to one place, and sends them to your store. Listing is free.",
  free: {
    title: "Free for every brand",
    items: [
      "Your products in search, categories and brand pages, in Arabic and English.",
      "Shoppers find your pieces by photo: they upload a picture and see the closest matches.",
      "Every “View at store” click goes to your own store, tagged utm_source=wardrobe so you see it in your analytics.",
      "Prices and stock stay in sync with your store.",
    ],
  },
  paid: {
    title: "Optional extras",
    items: [
      "Featured placement on the home page and at the top of your categories, labelled “Sponsored”.",
      "A monthly report: store visits we sent you, your most visited products and orders.",
      "Your own discount code shown on your product pages.",
      "Selling on Wardrobe: orders sent straight to you by email or WhatsApp.",
    ],
  },
  steps: {
    title: "How it works",
    items: [
      "Send us your brand and store link with the form below.",
      "We add your products and you check them.",
      "Your brand goes live. You can ask for corrections or removal any time.",
    ],
  },
  form: {
    title: "Get listed",
    brand: "Brand name",
    store: "Store website or Instagram",
    name: "Your name",
    email: "Email",
    phone: "Phone (optional)",
    message: "Anything else? (optional)",
    send: "Send",
    sending: "Sending…",
    sent: "Thanks! We'll get back to you by email.",
    failed: "Couldn't send. Please try again.",
    required: "Please fill in this field.",
    invalidEmail: "Please enter a valid email.",
    tooMany: "Too many requests. Please try again later.",
  },
};

const brandsAr: typeof brandsEn = {
  title: "اعرض البراند بتاعك على دولاب",
  intro: "دولاب بيجمع الناس اللي بتدوّر على لبس مصري في مكان واحد، ويوديهم لمتجرك. الظهور مجاني.",
  free: {
    title: "مجانًا لكل براند",
    items: [
      "منتجاتك تظهر في البحث والأقسام وصفحة البراند، بالعربي والإنجليزي.",
      "الناس تلاقي قطعك بالصورة: يرفع صورة ويشوف أقرب حاجات ليها.",
      "كل ضغطة على «اعرض في المتجر» بتروح لمتجرك إنت، ومعاها utm_source=wardrobe عشان تشوفها في التحليلات بتاعتك.",
      "الأسعار والمخزون بيتحدثوا مع متجرك.",
    ],
  },
  paid: {
    title: "إضافات اختيارية",
    items: [
      "مكان مميز في الصفحة الأولى وأول الأقسام بتاعتك، ومكتوب عليه «مُموّل».",
      "تقرير شهري: الزيارات اللي بعتناها لمتجرك، وأكتر منتجاتك اتشافت، والأوردرات.",
      "كود خصم خاص بيك يظهر في صفحات منتجاتك.",
      "البيع من خلال دولاب: الأوردرات بتوصلك على الإيميل أو واتساب.",
    ],
  },
  steps: {
    title: "إزاي",
    items: [
      "ابعتلنا اسم البراند ولينك المتجر من الفورم اللي تحت.",
      "بنضيف منتجاتك وإنت تراجعها.",
      "البراند يظهر على الموقع، وتقدر تطلب تصحيح أو حذف في أي وقت.",
    ],
  },
  form: {
    title: "سجّل البراند",
    brand: "اسم البراند",
    store: "موقع المتجر أو الإنستجرام",
    name: "اسمك",
    email: "الإيميل",
    phone: "التليفون (اختياري)",
    message: "حاجة تانية؟ (اختياري)",
    send: "ابعت",
    sending: "بنبعت…",
    sent: "شكرًا! هنرد عليك على الإيميل.",
    failed: "معرفناش نبعت. جرّب تاني.",
    required: "املا الخانة دي.",
    invalidEmail: "اكتب إيميل صحيح.",
    tooMany: "طلبات كتير. جرّب بعد شوية.",
  },
};

export function forBrands(locale: Locale) {
  return locale === "ar" ? brandsAr : brandsEn;
}
