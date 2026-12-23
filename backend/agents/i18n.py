"""跨文化本地化语料库。

覆盖：
- 目标市场 → 语言/方向/本地货币格式
- 产品名称本地化与可验证卖点抽取
- 本地化产品页文案（德语、英语、日语、阿拉伯语、法语）
- 本地化社媒短视频分镜、贴文与广告标题模板
- B2B 询盘与双语回复邮件模板

所有文案模板避免使用“100%”“最佳/No.1”“环保漂绿”等高风险绝对化表述；
演示用的 v1 合规瑕疵由 LocalizationStudio 显式注入，而不是写死在语料库中。
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

LANGUAGE_BY_COUNTRY: dict[str, str] = {
    "美国": "en",
    "德国": "de",
    "法国": "fr",
    "英国": "en",
    "日本": "ja",
    "澳大利亚": "en",
    "加拿大": "en",
    "新加坡": "en",
    "阿联酋": "ar",
}

LANGUAGE_META: dict[str, dict[str, str]] = {
    "de": {"name": "Deutsch", "html_lang": "de", "dir": "ltr"},
    "en": {"name": "English", "html_lang": "en", "dir": "ltr"},
    "ja": {"name": "日本語", "html_lang": "ja", "dir": "ltr"},
    "ar": {"name": "العربية", "html_lang": "ar", "dir": "rtl"},
    "fr": {"name": "Français", "html_lang": "fr", "dir": "ltr"},
}

CURRENCY_SYMBOLS: dict[str, str] = {
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
    "JPY": "¥",
    "AUD": "A$",
    "CAD": "C$",
    "SGD": "S$",
    "AED": "د.إ",
}

COUNTRY_NAMES_LOCALIZED: dict[str, dict[str, str]] = {
    "de": {
        "美国": "USA",
        "德国": "Deutschland",
        "法国": "Frankreich",
        "英国": "Vereinigtes Königreich",
        "日本": "Japan",
        "澳大利亚": "Australien",
        "加拿大": "Kanada",
        "新加坡": "Singapur",
        "阿联酋": "Vereinigte Arabische Emirate",
    },
    "en": {
        "美国": "the United States",
        "德国": "Germany",
        "法国": "France",
        "英国": "the United Kingdom",
        "日本": "Japan",
        "澳大利亚": "Australia",
        "加拿大": "Canada",
        "新加坡": "Singapore",
        "阿联酋": "the United Arab Emirates",
    },
    "ja": {
        "美国": "アメリカ",
        "德国": "ドイツ",
        "法国": "フランス",
        "英国": "イギリス",
        "日本": "日本",
        "澳大利亚": "オーストラリア",
        "加拿大": "カナダ",
        "新加坡": "シンガポール",
        "阿联酋": "アラブ首長国連邦",
    },
    "ar": {
        "美国": "الولايات المتحدة",
        "德国": "ألمانيا",
        "法国": "فرنسا",
        "英国": "المملكة المتحدة",
        "日本": "اليابان",
        "澳大利亚": "أستراليا",
        "加拿大": "كندا",
        "新加坡": "سنغافورة",
        "阿联酋": "الإمارات العربية المتحدة",
    },
    "fr": {
        "美国": "États-Unis",
        "德国": "Allemagne",
        "法国": "France",
        "英国": "Royaume-Uni",
        "日本": "Japon",
        "澳大利亚": "Australie",
        "加拿大": "Canada",
        "新加坡": "Singapour",
        "阿联酋": "Émirats arabes unis",
    },
}

CATEGORY_LABELS_LOCALIZED: dict[str, dict[str, str]] = {
    "de": {
        "general": "Alltagsprodukt",
        "electronics": "Elektronik",
        "smart_home": "Smart Home",
        "beauty": "Beauty & Pflege",
        "fashion": "Mode & Accessoires",
        "pet": "Tierbedarf",
        "outdoor": "Outdoor & Camping",
        "toys": "Spielzeug",
    },
    "en": {
        "general": "Everyday product",
        "electronics": "Electronics",
        "smart_home": "Smart home",
        "beauty": "Beauty & care",
        "fashion": "Fashion & accessories",
        "pet": "Pet supplies",
        "outdoor": "Outdoor & camping",
        "toys": "Toys",
    },
    "ja": {
        "general": "日用品",
        "electronics": "電子機器",
        "smart_home": "スマートホーム",
        "beauty": "ビューティー・ケア",
        "fashion": "ファッション・雑貨",
        "pet": "ペット用品",
        "outdoor": "アウトドア・キャンプ",
        "toys": "おもちゃ",
    },
    "ar": {
        "general": "منتج يومي",
        "electronics": "إلكترونيات",
        "smart_home": "منزل ذكي",
        "beauty": "العناية والجمال",
        "fashion": "أزياء وإكسسوارات",
        "pet": "مستلزمات الحيوانات الأليفة",
        "outdoor": "التخييم والأنشطة الخارجية",
        "toys": "ألعاب",
    },
    "fr": {
        "general": "Produit du quotidien",
        "electronics": "Électronique",
        "smart_home": "Maison connectée",
        "beauty": "Beauté et soins",
        "fashion": "Mode et accessoires",
        "pet": "Animalerie",
        "outdoor": "Plein air et camping",
        "toys": "Jouets",
    },
}

UI_COPY: dict[str, dict[str, Any]] = {
    "de": {
        "features_kicker": "FUNKTIONEN",
        "features_title": "Was dieses Produkt kann",
        "features_note": "Konkrete Funktionen, die im Alltag und draußen den Unterschied machen.",
        "hero_lede": "Klare Funktionen, nachvollziehbare Angaben und ein Preis, der mit unserem Angebot bestätigt wird.",
        "use_cases_note": "Gemacht für die Situationen, in denen es wirklich zählt.",
        "trust_note": "Transparente Bedingungen, bevor du anfragst.",
        "specs_kicker": "TECHNISCHE DATEN",
        "specs_title": "Technische Daten",
        "specs_note": "Angaben gemäß Produktprofil; vor Verkauf zu verifizieren.",
        "use_cases_kicker": "EINSATZBEREICHE",
        "use_cases_title": "Ideal für",
        "trust_kicker": "VERTRAUEN",
        "trust_title": "Klare Bedingungen",
        "faq_kicker": "FAQ",
        "faq_title": "Häufige Fragen",
        "final_kicker": "NÄCHSTER SCHRITT",
        "final_title": "Bereit für den nächsten Einsatz?",
        "final_body": "Preis, Versand und Rückgabe werden mit unserem Angebot bestätigt.",
        "cta_b2c": "Angebot anfragen",
        "cta_b2b": "Angebot anfragen",
        "secondary_cta": "Technische Daten ansehen",
        "price_note_b2c": "Preis inkl. MwSt., zzgl. Versand",
        "price_note_b2b": "Unverbindliche Preisempfehlung (UVP)",
        "trust_payment": "Klare Zahlungsbedingungen",
        "trust_returns": "Rückgabe nach Widerrufsrecht",
        "trust_docs": "Produkt- und Konformitätsunterlagen",
        "trust_support": "Unterstützung bei Fragen",
        "weight": "Gewicht",
        "protection": "Schutzart",
        "charging": "Laden",
        "battery": "Akku",
        "modes": "Lichtmodi",
        "brightness": "Lichtleistung",
        "material": "Material",
        "capacity": "Fassungsvermögen",
        "use_case": "Einsatzbereiche",
        "in_box": "Lieferumfang",
        "category": "Kategorie",
        "legal_title": "Rechtliche Angaben",
        "footer_note": "Produktseite für den deutschen Markt.",
        "product_label": "Produkt",
        "price_label": "Preis",
        "battery_integrated": "Integrierter Akku",
        "integrated_short": "integriert",
        "multiple_modes": "Mehrere Lichtmodi",
        "faq": [
            (
                "Wo finde ich die technischen Daten?",
                "Die wichtigsten Angaben sind in der Tabelle auf dieser Seite zusammengefasst.",
            ),
            (
                "Wie wird der Versand berechnet?",
                "Die Versandkosten werden mit dem Angebot bestätigt; die Lieferzeit wird mit Ihrer Anfrage abgestimmt.",
            ),
            (
                "Welche Unterlagen werden bereitgestellt?",
                "Die relevanten Produkt- und Konformitätsunterlagen werden vor dem Verkauf ergänzt und auf Anfrage bereitgestellt.",
            ),
        ],
    },
    "en": {
        "features_kicker": "FEATURES",
        "features_title": "What it does",
        "features_note": "Concrete features that make a difference in real use.",
        "hero_lede": "Clear functions, honest details and a price confirmed with your quote.",
        "use_cases_note": "Made for the moments that matter.",
        "trust_note": "Clear terms before you request a quote.",
        "specs_kicker": "SPECIFICATIONS",
        "specs_title": "Specifications",
        "specs_note": "Details based on the supplied product profile; verify before sale.",
        "use_cases_kicker": "USE CASES",
        "use_cases_title": "Ideal for",
        "trust_kicker": "TRUST",
        "trust_title": "Clear terms",
        "faq_kicker": "FAQ",
        "faq_title": "Frequently asked questions",
        "final_kicker": "NEXT STEP",
        "final_title": "Ready for the next use?",
        "final_body": "Price, shipping and returns are confirmed with our quote.",
        "cta_b2c": "Request a quote",
        "cta_b2b": "Request a quote",
        "secondary_cta": "View specifications",
        "price_note_b2c": "Price incl. tax, plus shipping",
        "price_note_b2b": "Suggested retail price",
        "trust_payment": "Clear payment terms",
        "trust_returns": "Returns under statutory rights",
        "trust_docs": "Product and conformity documents",
        "trust_support": "Support for your questions",
        "weight": "Weight",
        "protection": "Protection",
        "charging": "Charging",
        "battery": "Battery",
        "modes": "Light modes",
        "brightness": "Light output",
        "material": "Material",
        "capacity": "Capacity",
        "use_case": "Use cases",
        "in_box": "In the box",
        "category": "Category",
        "legal_title": "Legal information",
        "footer_note": "Product page for the selected market.",
        "product_label": "Product",
        "price_label": "Price",
        "battery_integrated": "Integrated battery",
        "integrated_short": "integrated",
        "multiple_modes": "Multiple light modes",
        "faq": [
            (
                "Where can I find the technical data?",
                "The key specifications are summarized in the table on this page.",
            ),
            (
                "How is shipping calculated?",
                "Shipping costs are confirmed in the quote; delivery times are agreed with your inquiry.",
            ),
            (
                "Which documents are provided?",
                "Relevant product and conformity documents are completed before sale and available on request.",
            ),
        ],
    },
    "ja": {
        "features_kicker": "特長",
        "features_title": "この製品の特長",
        "features_note": "実際の使用シーンで差が出る具体的な機能。",
        "hero_lede": "分かりやすい機能、透明な情報、お見積りで確定する価格。",
        "use_cases_note": "本当に必要な場面のために。",
        "trust_note": "お問い合わせ前に、明確な条件を。",
        "specs_kicker": "仕様",
        "specs_title": "仕様",
        "specs_note": "提供された製品情報に基づく内容です。販売前に確認してください。",
        "use_cases_kicker": "用途",
        "use_cases_title": "おすすめのシーン",
        "trust_kicker": "安心",
        "trust_title": "明確な条件",
        "faq_kicker": "FAQ",
        "faq_title": "よくある質問",
        "final_kicker": "次のステップ",
        "final_title": "次のシーンへ。",
        "final_body": "価格・送料・返品条件はお見積りで確認できます。",
        "cta_b2c": "見積を依頼",
        "cta_b2b": "見積を依頼",
        "secondary_cta": "仕様を見る",
        "price_note_b2c": "税込価格・送料別",
        "price_note_b2b": "参考小売価格（税込）",
        "trust_payment": "明確な支払条件",
        "trust_returns": "返品規定に基づく返品",
        "trust_docs": "製品・適合性書類",
        "trust_support": "質問サポート",
        "weight": "重量",
        "protection": "保護等級",
        "charging": "充電",
        "battery": "バッテリー",
        "modes": "ライトモード",
        "brightness": "明るさ",
        "material": "素材",
        "capacity": "容量",
        "use_case": "用途",
        "in_box": "同梱物",
        "category": "カテゴリ",
        "legal_title": "法的情報",
        "footer_note": "対象市場向けの製品ページです。",
        "product_label": "製品",
        "price_label": "価格",
        "battery_integrated": "内蔵バッテリー",
        "integrated_short": "内蔵",
        "multiple_modes": "複数のライトモード",
        "faq": [
            (
                "技術仕様はどこで確認できますか？",
                "このページの表に主な仕様をまとめています。",
            ),
            (
                "送料はどのように計算されますか？",
                "送料はお見積りでご案内し、配送時期はご相談のうえ確定します。",
            ),
            (
                "どのような書類が提供されますか？",
                "販売前に必要な製品・適合性書類を整備し、ご要望に応じて提供します。",
            ),
        ],
    },
    "ar": {
        "features_kicker": "المزايا",
        "features_title": "ما الذي يقدمه المنتج",
        "features_note": "مزايا عملية تصنع الفرق في الاستخدام اليومي.",
        "hero_lede": "وظائف واضحة وتفاصيل شفافة وسعر يتأكد مع عرض السعر.",
        "use_cases_note": "مصمم للحظات التي تهم فعلًا.",
        "trust_note": "شروط واضحة قبل طلب عرض السعر.",
        "specs_kicker": "المواصفات",
        "specs_title": "المواصفات",
        "specs_note": "المعلومات مبنية على وصف المنتج المقدم؛ يجب التحقق منها قبل البيع.",
        "use_cases_kicker": "الاستخدامات",
        "use_cases_title": "مناسب لـ",
        "trust_kicker": "الثقة",
        "trust_title": "شروط واضحة",
        "faq_kicker": "الأسئلة",
        "faq_title": "الأسئلة الشائعة",
        "final_kicker": "الخطوة التالية",
        "final_title": "هل أنت مستعد للاستخدام القادم؟",
        "final_body": "يتم تأكيد السعر والشحن والإرجاع مع عرض السعر.",
        "cta_b2c": "اطلب عرض سعر",
        "cta_b2b": "اطلب عرض سعر",
        "secondary_cta": "عرض المواصفات",
        "price_note_b2c": "السعر شامل الضريبة، دون رسوم الشحن",
        "price_note_b2b": "سعر بيع مقترح",
        "trust_payment": "شروط دفع واضحة",
        "trust_returns": "الإرجاع وفق الأحكام القانونية",
        "trust_docs": "مستندات المنتج والمطابقة",
        "trust_support": "دعم للاستفسارات",
        "weight": "الوزن",
        "protection": "الحماية",
        "charging": "الشحن",
        "battery": "البطارية",
        "modes": "أوضاع الإضاءة",
        "brightness": "شدة الإضاءة",
        "material": "المادة",
        "capacity": "السعة",
        "use_case": "الاستخدامات",
        "in_box": "محتويات العلبة",
        "category": "الفئة",
        "legal_title": "معلومات قانونية",
        "footer_note": "صفحة منتج للسوق المستهدف.",
        "product_label": "المنتج",
        "price_label": "السعر",
        "battery_integrated": "بطارية مدمجة",
        "integrated_short": "مدمجة",
        "multiple_modes": "أوضاع إضاءة متعددة",
        "faq": [
            (
                "أين أجد البيانات الفنية؟",
                "نلخص المواصفات الرئيسية في الجدول أدناه.",
            ),
            (
                "كيف تُحسب تكلفة الشحن؟",
                "تُؤكد تكلفة الشحن في عرض السعر، ويُتفق على موعد التسليم عبر الاستفسار.",
            ),
            (
                "ما المستندات المتوفرة؟",
                "نستكمل مستندات المنتج والمطابقة ذات الصلة قبل البيع ونوفرها عند الطلب.",
            ),
        ],
    },
    "fr": {
        "features_kicker": "FONCTIONS",
        "features_title": "Ce que ce produit apporte",
        "features_note": "Des fonctions concrètes qui font la différence à l'usage.",
        "hero_lede": "Des fonctions claires, des informations honnêtes et un prix confirmé avec notre devis.",
        "use_cases_note": "Pensé pour les moments qui comptent vraiment.",
        "trust_note": "Des conditions claires avant de demander un devis.",
        "specs_kicker": "CARACTÉRISTIQUES",
        "specs_title": "Caractéristiques",
        "specs_note": "Informations issues du profil produit fourni ; à vérifier avant la vente.",
        "use_cases_kicker": "USAGES",
        "use_cases_title": "Idéal pour",
        "trust_kicker": "CONFIANCE",
        "trust_title": "Des conditions claires",
        "faq_kicker": "FAQ",
        "faq_title": "Questions fréquentes",
        "final_kicker": "ÉTAPE SUIVANTE",
        "final_title": "Prêt pour la prochaine utilisation ?",
        "final_body": "Le prix, la livraison et les retours sont confirmés dans notre devis.",
        "cta_b2c": "Demander un devis",
        "cta_b2b": "Demander un devis",
        "secondary_cta": "Voir les caractéristiques",
        "price_note_b2c": "Prix TTC, hors frais de port",
        "price_note_b2b": "Prix de vente conseillé",
        "trust_payment": "Conditions de paiement claires",
        "trust_returns": "Retour selon les droits légaux",
        "trust_docs": "Documents produit et de conformité",
        "trust_support": "Assistance pour vos questions",
        "weight": "Poids",
        "protection": "Protection",
        "charging": "Recharge",
        "battery": "Batterie",
        "modes": "Modes d'éclairage",
        "brightness": "Puissance lumineuse",
        "material": "Matériau",
        "capacity": "Capacité",
        "use_case": "Usages",
        "in_box": "Contenu",
        "category": "Catégorie",
        "legal_title": "Informations légales",
        "footer_note": "Page produit pour le marché ciblé.",
        "product_label": "Produit",
        "price_label": "Prix",
        "battery_integrated": "Batterie intégrée",
        "integrated_short": "intégrée",
        "multiple_modes": "Plusieurs modes d'éclairage",
        "faq": [
            (
                "Où trouver les données techniques ?",
                "Les principales caractéristiques sont résumées dans le tableau ci-dessous.",
            ),
            (
                "Comment les frais de port sont-ils calculés ?",
                "Les frais de port sont confirmés dans le devis ; le délai est convenu avec votre demande.",
            ),
            (
                "Quels documents sont fournis ?",
                "Les documents produit et de conformité pertinents sont complétés avant la vente et disponibles sur demande.",
            ),
        ],
    },
}

INQUIRY_COPY: dict[str, dict[str, str]] = {
    "de": {
        "nav": "Kontakt",
        "kicker": "ANFRAGE",
        "title": "Sagen Sie uns, was Sie brauchen",
        "note": "Nennen Sie Menge, Zielmarkt und Anforderungen. Ihre Anfrage wird als lokaler Lead gespeichert und vom Vertrieb geprüft.",
        "name": "Name",
        "email": "E-Mail",
        "quantity": "Menge / Interesse",
        "message": "Nachricht",
        "message_placeholder": "Welche Spezifikation, Konformitätsfrage oder Lieferanforderung ist Ihnen am wichtigsten?",
        "submit": "Anfrage senden",
        "privacy": "Ihre Angaben werden im lokalen Lead-Speicher dieses Demos gespeichert und nur zur Bearbeitung Ihrer Anfrage verwendet; keine Weitergabe an Dritte.",
        "submitting": "Wird übermittelt…",
        "error": "Übermittlung fehlgeschlagen. Bitte prüfen Sie Ihre Angaben und versuchen Sie es erneut.",
        "success": "Vielen Dank — Ihre Anfrage wurde gespeichert. Wir melden uns zeitnah.",
        "quantity_placeholder": "z. B. 1 / 100 / 500 / 1.000",
        "name_placeholder": "Ihr Name",
        "email_placeholder": "sie@unternehmen.de",
    },
    "en": {
        "nav": "Contact",
        "kicker": "INQUIRY",
        "title": "Tell us what you need",
        "note": "Share your quantity, destination and requirements. Your inquiry is saved as a local lead for sales follow-up.",
        "name": "Name",
        "email": "Email",
        "quantity": "Quantity / interest",
        "message": "Message",
        "message_placeholder": "Which specification, certification or delivery question matters most?",
        "submit": "Send inquiry",
        "privacy": "Your details are stored in this demo's local lead store and used only to respond to your inquiry; not shared with third parties.",
        "submitting": "Sending…",
        "error": "Submission failed. Please check your details and try again.",
        "success": "Thank you — your inquiry has been saved. We will follow up shortly.",
        "quantity_placeholder": "e.g. 1 / 100 / 500 / 1,000",
        "name_placeholder": "Your name",
        "email_placeholder": "you@company.com",
    },
    "ja": {
        "nav": "お問い合わせ",
        "kicker": "INQUIRY",
        "title": "ご希望の内容をお聞かせください",
        "note": "数量、仕向地、ご要望をご記入ください。お問い合わせはローカルに保存され、担当者が確認します。",
        "name": "お名前",
        "email": "メールアドレス",
        "quantity": "数量・ご関心",
        "message": "メッセージ",
        "message_placeholder": "仕様・認証・納期で特に確認したい点は？",
        "submit": "お問い合わせを送る",
        "privacy": "ご入力内容はこのデモのローカル問い合わせ保存先に記録され、ご返信のためだけに使用します。第三者には提供しません。",
        "submitting": "送信中…",
        "error": "送信に失敗しました。入力内容をご確認のうえ、再度お試しください。",
        "success": "ありがとうございます。お問い合わせを保存しました。担当者より追ってご連絡します。",
        "quantity_placeholder": "例：1 / 100 / 500 / 1,000",
        "name_placeholder": "お名前",
        "email_placeholder": "you@company.com",
    },
    "ar": {
        "nav": "تواصل",
        "kicker": "استفسار",
        "title": "أخبرنا بما تحتاجه",
        "note": "شاركنا الكمية والسوق والاحتياجات. سيتم حفظ استفسارك محليًا ليتابعه فريق المبيعات.",
        "name": "الاسم",
        "email": "البريد الإلكتروني",
        "quantity": "الكمية / الاهتمام",
        "message": "الرسالة",
        "message_placeholder": "ما أهم مواصفة أو شهادة أو شرط تسليم تود مناقشته؟",
        "submit": "إرسال الاستفسار",
        "privacy": "سيتم حفظ بياناتك في مخزن الاستفسارات المحلي لهذا العرض التجريبي واستخدامها للرد على استفسارك فقط، دون مشاركتها مع أطراف ثالثة.",
        "submitting": "جارٍ الإرسال…",
        "error": "تعذر الإرسال. يرجى التحقق من البيانات والمحاولة مرة أخرى.",
        "success": "شكرًا — تم حفظ استفسارك وسيتواصل معك فريق المبيعات قريبًا.",
        "quantity_placeholder": "مثال: 1 / 100 / 500 / 1,000",
        "name_placeholder": "اسمك",
        "email_placeholder": "you@company.com",
    },
    "fr": {
        "nav": "Contact",
        "kicker": "DEMANDE",
        "title": "Dites-nous ce qu'il vous faut",
        "note": "Indiquez quantité, destination et besoins. Votre demande est enregistrée comme lead local puis traitée par l'équipe commerciale.",
        "name": "Nom",
        "email": "E-mail",
        "quantity": "Quantité / intérêt",
        "message": "Message",
        "message_placeholder": "Quelle spécification, certification ou question de livraison est la plus importante ?",
        "submit": "Envoyer la demande",
        "privacy": "Vos informations sont stockées dans le registre local de cette démo et utilisées uniquement pour répondre à votre demande ; elles ne sont pas partagées avec des tiers.",
        "submitting": "Envoi…",
        "error": "L'envoi a échoué. Vérifiez vos informations et réessayez.",
        "success": "Merci — votre demande a été enregistrée. Nous reviendrons vers vous rapidement.",
        "quantity_placeholder": "ex. 1 / 100 / 500 / 1 000",
        "name_placeholder": "Votre nom",
        "email_placeholder": "vous@entreprise.fr",
    },
}

QUALITY_COPY: dict[str, dict[str, str]] = {
    "de": {
        "kicker": "QUALITÄT & KONFORMITÄT",
        "title": "Für den Zielmarkt vorbereitet",
        "note": "Qualitäts- und Konformitätsarbeit hinter dieser Seite. Rechtliche Pflichtangaben stehen im Legal-Bereich; Zertifikatsnummern und Prüfberichte werden vor dem Launch ergänzt.",
        "generic_safety": "Allgemeine Produktsicherheit & Rückverfolgbarkeit",
        "generic_docs": "Konformitäts- und Prüfunterlagen liegen vor",
    },
    "en": {
        "kicker": "QUALITY & COMPLIANCE",
        "title": "Built for the target market",
        "note": "The quality and compliance work behind this page. Required legal disclosures are listed in the legal section; certificate numbers and test report references are completed before launch.",
        "generic_safety": "General product safety & traceability",
        "generic_docs": "Conformity and test records kept on file",
    },
    "ja": {
        "kicker": "品質と適合性",
        "title": "対象市場に向けた品質づくり",
        "note": "このページの背景にある品質・適合性の取り組みです。法定開示は法的情報セクションに記載し、証明書番号や試験報告書は販売前に補完します。",
        "generic_safety": "製品の一般安全と追跡可能性",
        "generic_docs": "適合性・試験記録を保管",
    },
    "ar": {
        "kicker": "الجودة والامتثال",
        "title": "مصمم للسوق المستهدف",
        "note": "عمل الجودة والامتثال وراء هذه الصفحة. الإفصاحات القانونية المطلوبة في قسم المعلومات القانونية، وتُستكمل أرقام الشهادات وتقارير الاختبار قبل الإطلاق.",
        "generic_safety": "سلامة المنتج العامة والتتبع",
        "generic_docs": "سجلات المطابقة والاختبار محفوظة",
    },
    "fr": {
        "kicker": "QUALITÉ & CONFORMITÉ",
        "title": "Pensé pour le marché cible",
        "note": "Le travail qualité et conformité derrière cette page. Les mentions légales obligatoires figurent dans la section légale ; numéros de certificats et rapports sont complétés avant lancement.",
        "generic_safety": "Sécurité générale du produit et traçabilité",
        "generic_docs": "Dossiers de conformité et d'essais conservés",
    },
}

# 产品/市场专项质量支柱：只选用不替代必填法定披露的条款，且在 v1/v2 都会出现。
# 法务强制披露（WEEE / LUCID / EU REP / FCC / Prop 65 / 宠物接触材料等）仍由
# required_disclosures 控制，不在该质量模块中提前满足，避免破坏 v1→v2 辩论。
QUALITY_PILLAR_LABELS: dict[str, dict[str, str]] = {
    "EU_CE_EMC_LVD_ROHS": {
        "de": "CE-Konformität – EMV / LVD / RoHS",
        "en": "CE conformity – EMC / LVD / RoHS",
        "ja": "CE適合性 – EMC / LVD / RoHS",
        "ar": "مطابقة CE – EMC / LVD / RoHS",
        "fr": "Conformité CE – CEM / DBT / RoHS",
    },
    "EU_RED": {
        "de": "Funkgeräte – RED",
        "en": "Radio Equipment Directive (RED)",
        "ja": "無線機器 – RED",
        "ar": "توجيه الأجهزة اللاسلكية (RED)",
        "fr": "Équipements radio – RED",
    },
    "EU_REACH_OUTDOOR": {
        "de": "REACH – Materialbeschränkungen",
        "en": "REACH material restrictions",
        "ja": "REACH 材料規制",
        "ar": "قيود مواد REACH",
        "fr": "REACH – restrictions de substances",
    },
    "EU_BATTERIES": {
        "de": "Batterien – UN38.3 & Rücknahme",
        "en": "Battery safety – UN38.3 & take-back",
        "ja": "バッテリー – UN38.3・回収",
        "ar": "سلامة البطاريات – UN38.3 وإعادة التدوير",
        "fr": "Batteries – UN38.3 et reprise",
    },
    "US_CPSC_GENERAL_SAFETY": {
        "de": "CPSC – Produktsicherheit & Rückverfolgbarkeit",
        "en": "CPSC general product safety & traceability",
        "ja": "CPSC 一般製品安全・追跡",
        "ar": "سلامة المنتج العامة والتتبع CPSC",
        "fr": "CPSC – sécurité générale et traçabilité",
    },
    "US_UL_ETL_SAFETY": {
        "de": "UL / ETL – Safety-Unterlagen (kanalabhängig)",
        "en": "UL / ETL – safety documentation (where required)",
        "ja": "UL / ETL – 安全資料（必要時）",
        "ar": "UL / ETL – وثائق السلامة عند الحاجة",
        "fr": "UL / ETL – documents de sécurité (si requis)",
    },
}

_QUALITY_PILLAR_ALLOWED = (
    "EU_CE_EMC_LVD_ROHS",
    "EU_RED",
    "EU_REACH_OUTDOOR",
    "EU_BATTERIES",
    "US_CPSC_GENERAL_SAFETY",
    "US_UL_ETL_SAFETY",
)


def build_quality_items(
    requirement_codes: Sequence[str],
    language: str,
    flags: Sequence[str] | None = None,
) -> list[dict[str, str]]:
    """把实际命中的质量/合规要求转成落地页与营销包共用的可见质量支柱。"""
    present = {str(code) for code in requirement_codes}
    flag_set = {str(flag) for flag in (flags or [])}
    items: list[dict[str, str]] = []
    for code in _QUALITY_PILLAR_ALLOWED:
        if code not in present:
            continue
        if code == "EU_RED" and flags is not None and "wireless" not in flag_set:
            continue
        label = QUALITY_PILLAR_LABELS.get(code, {}).get(language, "")
        if label:
            items.append({"code": code, "label": label})
    if not items:
        copy = QUALITY_COPY.get(language, QUALITY_COPY["en"])
        items = [
            {"code": "GENERIC_SAFETY", "label": copy["generic_safety"]},
            {"code": "GENERIC_DOCS", "label": copy["generic_docs"]},
        ]
    return items


HERO_TITLES: dict[str, dict[str, str]] = {
    "de": {
        "lighting_outdoor": "Licht, das mit der Sonne arbeitet.",
        "outdoor": "Für draußen gemacht.",
        "pet_water": "Frisches Wasser, wo immer ihr seid.",
        "pet_feeder": "Fütterungszeit – auch wenn du unterwegs bist.",
        "pet": "Für den Alltag mit Haustier.",
        "default": "Klar durchdacht für den Alltag.",
    },
    "en": {
        "lighting_outdoor": "Own the night, naturally.",
        "outdoor": "Built for the outdoors.",
        "pet_water": "Fresh water, wherever you go.",
        "pet_feeder": "Dinner on time, even when you're away.",
        "pet": "Everyday care for your pet.",
        "default": "Thoughtfully made for everyday use.",
    },
    "ja": {
        "lighting_outdoor": "夜を、もっと安心に。",
        "outdoor": "アウトドアのために。",
        "pet_water": "どこでも、新鮮な水分補給を。",
        "pet_feeder": "留守番の日も、いつものごはん時間に。",
        "pet": "毎日のペットケアに。",
        "default": "毎日に、確かな使いやすさを。",
    },
    "ar": {
        "lighting_outdoor": "ضوء يرافقك في كل رحلة.",
        "outdoor": "مصمم للأنشطة الخارجية.",
        "pet_water": "ماء نقي لرفيقك في كل رحلة.",
        "pet_feeder": "موعد الوجبة في وقته، حتى وأنت بعيد.",
        "pet": "عناية يومية لحيوانك الأليف.",
        "default": "تصميم عملي ليومك.",
    },
    "fr": {
        "lighting_outdoor": "La lumière qui vous suit.",
        "outdoor": "Pensé pour le plein air.",
        "pet_water": "De l'eau fraîche, partout avec vous.",
        "pet_feeder": "L'heure du repas, même quand vous êtes absent.",
        "pet": "Le soin quotidien de votre animal.",
        "default": "Bien pensé pour chaque jour.",
    },
}

USE_CASES: dict[str, dict[str, list[str]]] = {
    "de": {
        "outdoor": ["Camping & Zelt", "Garten & Terrasse", "Notfallvorsorge", "Wohnmobil & Reisen"],
        "pet": ["Gassi gehen", "Autofahrten", "Wandern & Camping", "Tagesausflüge"],
        "pet_feeder": ["Lange Arbeitstage", "Wochenendausflüge", "Haushalte mit mehreren Haustieren", "Die tägliche Fütterungsroutine"],
        "default": ["Alltag", "Unterwegs", "Zuhause", "Als Geschenk"],
    },
    "en": {
        "outdoor": ["Camping & tents", "Garden & patio", "Emergency preparedness", "RV & road trips"],
        "pet": ["Walks", "Car rides", "Hiking & camping", "Day trips"],
        "pet_feeder": ["Long workdays", "Weekend getaways", "Multi-pet homes", "Everyday feeding routines"],
        "default": ["Everyday use", "On the go", "At home", "Gift-ready"],
    },
    "ja": {
        "outdoor": ["キャンプ・テント", "庭・テラス", "防災・停電時", "車中泊・旅行"],
        "pet": ["散歩", "ドライブ", "ハイキング・キャンプ", "日帰りお出かけ"],
        "pet_feeder": ["仕事が長引く日", "週末のお出かけ", "多頭飼いの家庭", "毎日の給餌ルーティン"],
        "default": ["日常使い", "外出先で", "自宅で", "ギフトにも"],
    },
    "ar": {
        "outdoor": ["التخييم والخيام", "الحديقة والشرفة", "الطوارئ", "الرحلات البرية"],
        "pet": ["النزهات", "الرحلات بالسيارة", "المشي والتخييم", "الرحلات اليومية"],
        "pet_feeder": ["أيام العمل الطويلة", "رحلات نهاية الأسبوع", "بيوت متعددة الحيوانات", "روتين التغذية اليومي"],
        "default": ["الاستخدام اليومي", "أثناء التنقل", "في المنزل", "هدية مناسبة"],
    },
    "fr": {
        "outdoor": ["Camping et tente", "Jardin et terrasse", "Préparation aux urgences", "Van et voyages"],
        "pet": ["Promenades", "Trajets en voiture", "Randonnée et camping", "Sorties à la journée"],
        "pet_feeder": ["Journées de travail chargées", "Week-ends en déplacement", "Foyers multi-animaux", "La routine quotidienne des repas"],
        "default": ["Usage quotidien", "En déplacement", "À la maison", "Idée cadeau"],
    },
}

FEATURE_ORDER: tuple[str, ...] = (
    "feed_schedule",
    "app_control",
    "anti_jam",
    "easy_clean",
    "pet_safe_materials",
    "dual_power",
    "solar",
    "ip",
    "usb_c",
    "modes",
    "battery",
    "brightness",
    "capacity",
    "leakproof",
    "food_grade",
    "quiet",
    "portable",
)

FEATURE_COPY: dict[str, dict[str, dict[str, str]]] = {
    "de": {
        "solar": {"title": "Solarladung", "description": "Energie über das Solarmodul sammeln – ohne Steckdose."},
        "ip": {"title": "Spritzwasserschutz", "description": "Für Tau, Regen und unebene Bedingungen im Freien."},
        "usb_c": {"title": "USB-C Notladung", "description": "Zwischen Sonne und Abenteuer flexibel nachladen."},
        "modes": {"title": "Mehrere Lichtmodi", "description": "Warmlicht, Kaltlicht und Notlicht für jede Situation."},
        "battery": {"title": "Integrierter Akku", "description": "Wiederaufladbar für lange Abende draußen."},
        "brightness": {"title": "Lichtleistung", "description": "Klare Helligkeit für Zelt, Tisch und Orientierung."},
        "capacity": {"title": "Praktisches Fassungsvermögen", "description": "Genug Reserve für unterwegs."},
        "leakproof": {"title": "Auslaufsicher", "description": "Dichter Verschluss für unterwegs."},
        "food_grade": {"title": "Lebensmittelechte Materialien", "description": "Für den Kontakt mit Wasser und Futter geeignet."},
        "quiet": {"title": "Leiser Betrieb", "description": "Unauffällig in Schlafzimmer und Wohnraum."},
        "portable": {"title": "Leicht & tragbar", "description": "Bequem im Rucksack oder in der Hand zu tragen."},
        "feed_schedule": {"title": "Fütterung nach Plan", "description": "Mahlzeiten und Portionen in der App planen – für eine verlässliche Routine."},
        "app_control": {"title": "Wi-Fi-App-Steuerung", "description": "Füttern prüfen und anpassen – zu Hause oder unterwegs."},
        "anti_jam": {"title": "Sanfter Auslass", "description": "Breiter Auslass und Verschlussklappe halten das Trockenfutter in Bewegung."},
        "pet_safe_materials": {"title": "Materialien mit Tierkontakt", "description": "Abnehmbarer Napf aus 304-Edelstahl und BPA-freier Behälter; Prüfunterlagen auf Anfrage."},
        "easy_clean": {"title": "Reinigung ohne Werkzeug", "description": "Behälter, Auslass und Napf lassen sich zum Spülen abnehmen."},
        "dual_power": {"title": "Doppelte Stromversorgung", "description": "USB-C plus Ersatzbatterien halten den Fütterungsplan auch bei Stromausfall aufrecht."},
    },
    "en": {
        "solar": {"title": "Solar charging", "description": "Collects energy from sunlight – no outlet needed."},
        "ip": {"title": "Splash protection", "description": "Ready for dew, rain and uneven nights outside."},
        "usb_c": {"title": "USB-C backup", "description": "Recharge flexibly when the sun takes a break."},
        "modes": {"title": "Multiple light modes", "description": "Warm white, cool white and an emergency mode for every situation."},
        "battery": {"title": "Built-in battery", "description": "Rechargeable for long evenings outdoors."},
        "brightness": {"title": "Light output", "description": "Clear brightness for the tent, table and orientation."},
        "capacity": {"title": "Practical capacity", "description": "Enough reserve for days out."},
        "leakproof": {"title": "Leak-resistant design", "description": "A secure seal for life on the move."},
        "food_grade": {"title": "Food-contact materials", "description": "Suitable for water and food-contact use."},
        "quiet": {"title": "Quiet operation", "description": "Unobtrusive in bedrooms and living spaces."},
        "portable": {"title": "Light and packable", "description": "Easy to carry in a backpack or by hand."},
        "feed_schedule": {"title": "Meals on schedule", "description": "Set meal times and portions in the app so breakfast and dinner stay on routine."},
        "app_control": {"title": "Wi-Fi app control", "description": "Check, adjust and feed from your phone — at home or on the way."},
        "anti_jam": {"title": "Low-jam dispensing", "description": "A wide chute and closing gate help keep kibble moving smoothly."},
        "pet_safe_materials": {"title": "Pet-contact materials", "description": "Removable 304 stainless steel bowl and BPA-free hopper; test documents available on request."},
        "easy_clean": {"title": "Tool-free cleaning", "description": "The hopper, chute and bowl detach for quick rinsing."},
        "dual_power": {"title": "Dual power backup", "description": "USB-C power plus backup batteries help keep scheduled meals running through a power cut."},
    },
    "ja": {
        "solar": {"title": "ソーラー充電", "description": "太陽光でエネルギーをためて、電源のない場所でも使えます。"},
        "ip": {"title": "防水・防滴保護", "description": "夜露や雨、屋外のさまざまな環境に対応します。"},
        "usb_c": {"title": "USB-C 充電", "description": "必要なときに USB-C でも充電できます。"},
        "modes": {"title": "複数のライトモード", "description": "暖色・寒色・非常灯から状況に合わせて選べます。"},
        "battery": {"title": "内蔵バッテリー", "description": "屋外の長い夜にも使える充電式です。"},
        "brightness": {"title": "明るさ", "description": "テント内、テーブル、夜道の目印に使える明るさです。"},
        "capacity": {"title": "使いやすい容量", "description": "外出先でも十分な量を備えられます。"},
        "leakproof": {"title": "漏れにくい設計", "description": "バッグの中でも安心して持ち運べます。"},
        "food_grade": {"title": "食品接触に配慮した素材", "description": "水やフードに触れる部分に使える素材です。"},
        "quiet": {"title": "静音設計", "description": "寝室やリビングでも気になりにくい動作です。"},
        "portable": {"title": "軽くて持ち運びやすい", "description": "リュックにも手にも収まりやすいサイズです。"},
        "feed_schedule": {"title": "計画どおりの給餌", "description": "アプリで食事の時間と量を設定し、毎日のリズムを保ちます。"},
        "app_control": {"title": "Wi-Fiアプリ操作", "description": "外出先や自宅から、スマホで給餌の確認と調整ができます。"},
        "anti_jam": {"title": "詰まりにくい出口", "description": "広めの出口と開閉ゲートで、ドライフードをスムーズに送り出します。"},
        "pet_safe_materials": {"title": "ペット接触素材", "description": "取り外せる304ステンレス製ボウルとBPAフリー容器。試験資料はご要望に応じて提供します。"},
        "easy_clean": {"title": "工具不要のお手入れ", "description": "容器・出口・ボウルを取り外して、すばやくすすげます。"},
        "dual_power": {"title": "二電源バックアップ", "description": "USB-C給電と予備電池で、停電時も給餌計画を続けやすくします。"},
    },
    "ar": {
        "solar": {"title": "شحن شمسي", "description": "يجمع الطاقة من ضوء الشمس دون الحاجة إلى مقبس."},
        "ip": {"title": "حماية من الرش", "description": "مناسب للندى والمطر والأجواء الخارجية."},
        "usb_c": {"title": "شحن USB-C", "description": "يمكن إعادة شحنه بمرونة عند الحاجة."},
        "modes": {"title": "أوضاع إضاءة متعددة", "description": "أوضاع دافئة وباردة ووضع طوارئ يناسب كل موقف."},
        "battery": {"title": "بطارية مدمجة", "description": "قابلة لإعادة الشحن للأمسيات الطويلة في الخارج."},
        "brightness": {"title": "شدة الإضاءة", "description": "إضاءة واضحة للخيمة والطاولة والتوجيه الليلي."},
        "capacity": {"title": "سعة عملية", "description": "كمية مناسبة للاستخدام خارج المنزل."},
        "leakproof": {"title": "تصميم مانع للتسرب", "description": "إغلاق محكم يناسب التنقل اليومي."},
        "food_grade": {"title": "مواد مناسبة لملامسة الطعام", "description": "مناسبة للاستخدام مع الماء والطعام."},
        "quiet": {"title": "تشغيل هادئ", "description": "لا يزعج في غرف النوم أو المساحات المعيشية."},
        "portable": {"title": "خفيف وسهل الحمل", "description": "يسهل حمله في الحقيبة أو باليد."},
        "feed_schedule": {"title": "وجبات في موعدها", "description": "حدد مواعيد الوجبات والكميات من التطبيق للحفاظ على الروتين اليومي."},
        "app_control": {"title": "تحكم عبر تطبيق Wi-Fi", "description": "تحقق من التغذية وعدّلها من هاتفك في المنزل أو أثناء التنقل."},
        "anti_jam": {"title": "فتحة توزيع مرنة", "description": "فتحة واسعة وبوابة إغلاق تساعد على استمرار تدفق الطعام الجاف بسلاسة."},
        "pet_safe_materials": {"title": "مواد ملامسة للحيوان", "description": "وعاء ستانلس ستيل 304 قابل للفصل ووعاء BPA-Free؛ تقارير الاختبار متاحة عند الطلب."},
        "easy_clean": {"title": "تنظيف بلا أدوات", "description": "يمكن فصل الخزان والفتحة والوعاء لشطفها بسرعة."},
        "dual_power": {"title": "تغذية احتياطية مزدوجة", "description": "USB-C وبطاريات احتياطية للمساعدة في استمرار الجدول عند انقطاع الكهرباء."},
    },
    "fr": {
        "solar": {"title": "Recharge solaire", "description": "Capture l'énergie du soleil, sans prise de courant."},
        "ip": {"title": "Protection contre les éclaboussures", "description": "Prêt pour la rosée, la pluie et les nuits dehors."},
        "usb_c": {"title": "Recharge USB-C", "description": "Rechargez facilement quand le soleil se cache."},
        "modes": {"title": "Plusieurs modes d'éclairage", "description": "Blanc chaud, blanc froid et mode urgence selon la situation."},
        "battery": {"title": "Batterie intégrée", "description": "Rechargeable pour les longues soirées en extérieur."},
        "brightness": {"title": "Puissance lumineuse", "description": "Un éclairage clair pour la tente, la table et l'orientation."},
        "capacity": {"title": "Capacité pratique", "description": "Une réserve utile pour les sorties."},
        "leakproof": {"title": "Conception étanche", "description": "Une fermeture sûre pour les déplacements."},
        "food_grade": {"title": "Matériaux adaptés au contact alimentaire", "description": "Convient à un usage avec l'eau et les aliments."},
        "quiet": {"title": "Fonctionnement silencieux", "description": "Discret en chambre et dans les espaces de vie."},
        "portable": {"title": "Léger et facile à transporter", "description": "Se glisse dans un sac à dos ou se porte à la main."},
        "feed_schedule": {"title": "Repas à l'heure", "description": "Programmez heures et portions dans l'application pour garder le rythme quotidien."},
        "app_control": {"title": "Contrôle par app Wi-Fi", "description": "Vérifiez et ajustez la distribution depuis votre téléphone, à la maison ou en déplacement."},
        "anti_jam": {"title": "Distribution fluide", "description": "Une ouverture large et une porte de fermeture aident les croquettes à circuler."},
        "pet_safe_materials": {"title": "Matériaux au contact de l'animal", "description": "Bol amovible en inox 304 et réservoir sans BPA ; rapports d'essai disponibles sur demande."},
        "easy_clean": {"title": "Nettoyage sans outil", "description": "Réservoir, goulotte et bol se démontent pour un rinçage rapide."},
        "dual_power": {"title": "Double alimentation", "description": "USB-C et piles de secours pour aider à maintenir les repas pendant une coupure de courant."},
    },
}

GENERIC_FEATURES: dict[str, list[tuple[str, str]]] = {
    "de": [
        ("Durchdacht im Alltag", "Klare Funktionen und verständliche Bedienung."),
        ("Transparente Angaben", "Preis, Versand und Bedingungen sind nachvollziehbar."),
        ("Unterstützung bei Fragen", "Kontakt und Produktinformationen auf einen Blick."),
    ],
    "en": [
        ("Thoughtful design", "Clear functions and straightforward use."),
        ("Transparent information", "Price, shipping and terms are easy to follow."),
        ("Support when needed", "Contact and product information in one place."),
    ],
    "ja": [
        ("毎日に馴染む設計", "分かりやすい機能と操作。"),
        ("透明な情報", "価格・配送・条件を分かりやすく表示。"),
        ("質問サポート", "連絡先と製品情報をまとめて確認。"),
    ],
    "ar": [
        ("تصميم عملي", "وظائف واضحة واستخدام سهل."),
        ("معلومات شفافة", "السعر والشحن والشروط موضحة بوضوح."),
        ("دعم عند الحاجة", "بيانات التواصل ومعلومات المنتج في مكان واحد."),
    ],
    "fr": [
        ("Pensé pour le quotidien", "Des fonctions claires et une utilisation simple."),
        ("Informations transparentes", "Prix, livraison et conditions faciles à comprendre."),
        ("Support à vos questions", "Contact et informations produit au même endroit."),
    ],
}

CHARGING_LABELS: dict[str, dict[str, str]] = {
    "de": {"solar": "Solar", "usb_c": "USB-C"},
    "en": {"solar": "Solar", "usb_c": "USB-C"},
    "ja": {"solar": "ソーラー", "usb_c": "USB-C"},
    "ar": {"solar": "شمسي", "usb_c": "USB-C"},
    "fr": {"solar": "Solaire", "usb_c": "USB-C"},
}

MATERIAL_NAMES: dict[str, dict[str, str]] = {
    "de": {"silicone": "Silikon", "abs": "ABS", "aluminium": "Aluminium", "stainless": "Edelstahl", "nylon": "Nylon", "cotton": "Baumwolle", "tpu": "TPU", "polyester": "Polyester"},
    "en": {"silicone": "silicone", "abs": "ABS", "aluminium": "aluminium", "stainless": "stainless steel", "nylon": "nylon", "cotton": "cotton", "tpu": "TPU", "polyester": "polyester"},
    "ja": {"silicone": "シリコーン", "abs": "ABS", "aluminium": "アルミニウム", "stainless": "ステンレス", "nylon": "ナイロン", "cotton": "コットン", "tpu": "TPU", "polyester": "ポリエステル"},
    "ar": {"silicone": "سيليكون", "abs": "ABS", "aluminium": "ألومنيوم", "stainless": "فولاذ مقاوم للصدأ", "nylon": "نايلون", "cotton": "قطن", "tpu": "TPU", "polyester": "بوليستر"},
    "fr": {"silicone": "silicone", "abs": "ABS", "aluminium": "aluminium", "stainless": "inox", "nylon": "nylon", "cotton": "coton", "tpu": "TPU", "polyester": "polyester"},
}

_CN_NUMERALS = (
    ("十", 10),
    ("九", 9),
    ("八", 8),
    ("七", 7),
    ("六", 6),
    ("五", 5),
    ("四", 4),
    ("三", 3),
    ("两", 2),
    ("二", 2),
    ("一", 1),
)

PRODUCT_NAME_PATTERNS: list[tuple[tuple[str, ...], dict[str, str]]] = [
    (
        ("太阳能", "露营灯"),
        {
            "de": "Tragbare Solarlampe für Camping",
            "en": "Portable Solar Camping Lantern",
            "ja": "ポータブルソーラーキャンプランタン",
            "ar": "فانوس تخييم محمول يعمل بالطاقة الشمسية",
            "fr": "Lanterne de camping solaire portable",
        },
    ),
    (
        ("露营灯",),
        {
            "de": "Tragbare Campinglampe",
            "en": "Portable Camping Lantern",
            "ja": "ポータブルキャンプランタン",
            "ar": "فانوس تخييم محمول",
            "fr": "Lanterne de camping portable",
        },
    ),
    (
        ("智能", "宠物", "喂食"),
        {
            "de": "Intelligenter kabelloser Haustierfutterautomat",
            "en": "Smart Wireless Pet Feeder",
            "ja": "スマートワイヤレス給餌器",
            "ar": "مغذي حيوانات أليفة ذكي لاسلكي",
            "fr": "Distributeur automatique connecté pour animaux",
        },
    ),
    (
        ("宠物", "喂食"),
        {
            "de": "Automatischer Haustierfutterautomat",
            "en": "Automatic Pet Feeder",
            "ja": "自動給餌器",
            "ar": "مغذي حيوانات أليفة تلقائي",
            "fr": "Distributeur automatique pour animaux",
        },
    ),
    (
        ("宠物", "饮水"),
        {
            "de": "Tragbare Trinkflasche für Haustiere",
            "en": "Portable Pet Water Bottle",
            "ja": "ペット用ポータブル給水ボトル",
            "ar": "زجاجة مياه محمولة للحيوانات الأليفة",
            "fr": "Bouteille d'eau portable pour animaux",
        },
    ),
    (
        ("香薰",),
        {
            "de": "Leiser Aroma-Diffuser",
            "en": "Quiet Aroma Diffuser",
            "ja": "静音アロマディフューザー",
            "ar": "موزع عطور هادئ",
            "fr": "Diffuseur d'arômes silencieux",
        },
    ),
]


@dataclass(frozen=True)
class Feature:
    code: str
    title: str
    description: str


def language_for_country(country: str) -> str:
    return LANGUAGE_BY_COUNTRY.get(country, "en")


def _localized_number(value: float | int, language: str, decimals: int = 0) -> str:
    raw = f"{float(value):,.{decimals}f}"
    if language == "de":
        return raw.replace(",", "§").replace(".", ",").replace("§", ".")
    if language == "fr":
        return raw.replace(",", "\u202f").replace(".", ",")
    return raw


def format_local_price(amount: float | int, currency: str, language: str) -> str:
    decimals = 0 if currency == "JPY" else 2
    number = _localized_number(amount, language, decimals)
    symbol = CURRENCY_SYMBOLS.get(currency, currency)
    if language in {"de", "fr", "ar"}:
        return f"{number} {symbol}"
    return f"{symbol}{number}"


def format_money_code(amount: float | int, currency: str, language: str) -> str:
    decimals = 0 if currency == "JPY" else 2
    number = _localized_number(amount, language, decimals)
    return f"{currency} {number}"


def format_weight(weight_kg: float, language: str) -> str:
    return f"{_localized_number(weight_kg, language, 2)} kg"


def quantity_unit(language: str) -> str:
    return {"de": "Stück", "en": "pcs", "ja": "個", "ar": "قطعة", "fr": "pièces"}.get(language, "pcs")


def localize_product_name(product_name: str, language: str) -> str:
    name = (product_name or "").strip()
    if not name:
        return "Product" if language == "en" else name
    for keywords, localized in PRODUCT_NAME_PATTERNS:
        if all(keyword in name for keyword in keywords):
            return localized.get(language, localized.get("en", name))
    if "灯" in name and any(keyword in name for keyword in ("露营", "户外", "氛围")):
        return {
            "de": "Stimmungsvolle Outdoor-Lampe",
            "en": "Ambient Outdoor Lamp",
            "ja": "アウトドアアンビエントライト",
            "ar": "مصباح خارجي للأجواء",
            "fr": "Lampe d'ambiance extérieure",
        }.get(language, name)
    if not re.search(r"[\u4e00-\u9fff]", name):
        return name
    return name


def _has(text: str, *keywords: str) -> bool:
    return any(keyword in text for keyword in keywords)


def _extract_int(text: str, patterns: tuple[str, ...]) -> int | None:
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            raw = match.group(1).replace(",", "")
            if raw.isdigit():
                return int(raw)
            for chinese, value in _CN_NUMERALS:
                if raw == chinese:
                    return value
            if raw in {"十", "十档"}:
                return 10
    return None


def _detect_materials(text: str) -> list[str]:
    mapping = {
        "silicone": ("硅胶", "silicone"),
        "abs": ("abs",),
        "aluminium": ("铝", "aluminium", "aluminum"),
        "stainless": ("不锈钢", "stainless steel", "stainless"),
        "nylon": ("尼龙", "nylon"),
        "cotton": ("棉", "cotton"),
        "tpu": ("tpu",),
        "polyester": ("聚酯", "polyester"),
    }
    found: list[str] = []
    lower = text.lower()
    for code, keywords in mapping.items():
        if any(keyword in lower for keyword in keywords):
            found.append(code)
    return found


def extract_feature_data(product_name: str, product_desc: str) -> dict[str, Any]:
    context = f"{product_name} {product_desc}"
    lower = context.lower()
    ip_match = re.search(r"\bIP\s*([0-9X]{2})\b", context, flags=re.IGNORECASE)
    battery_match = re.search(r"(\d{3,6})\s*(?:mah|毫安时|毫安)", context, flags=re.IGNORECASE)
    capacity_match = re.search(r"(\d{2,5}(?:\.\d+)?)\s*(?:ml|毫升)", context, flags=re.IGNORECASE)
    capacity_liter_match = re.search(
        r"(\d+(?:\.\d+)?)\s*(?:l|liter|litre|升)(?![a-zA-Z])", context, flags=re.IGNORECASE
    )
    brightness_match = re.search(r"(\d{2,6})\s*(?:lm|lumen|流明)", context, flags=re.IGNORECASE)
    modes_count = _extract_int(
        context,
        (
            r"([一二两三四五六七八九十\d]+)\s*(?:档|种|级|段)\s*(?:亮度|灯光|照明|模式|光)",
            r"(\d+)\s*(?:light(?:ing)?\s+)?modes?",
        ),
    )
    modes_flag = bool(
        modes_count
        or (
            any(keyword in lower for keyword in ("模式", "modes", "modi", "lighting modes"))
            and any(keyword in lower for keyword in ("灯", "light", "亮度", "lamp", "lantern"))
        )
    )
    solar = any(keyword in lower for keyword in ("太阳能", "solar", "photovolta", "solarlampe"))
    usb_c = bool(re.search(r"usb[-\s]?c|type[-\s]?c", lower, flags=re.IGNORECASE))
    battery = bool(
        battery_match
        or any(keyword in lower for keyword in ("电池", "battery", "akku", "rechargeable", "充电"))
        or solar
    )
    water_resistant = any(
        keyword in lower
        for keyword in ("防水", "防泼水", "waterproof", "water-resistant", "spritzwasser", "étanche", "防滴")
    )
    feed_schedule = any(
        keyword in lower
        for keyword in (
            "定时",
            "喂食计划",
            "feeding schedule",
            "scheduled feeding",
            "meal schedule",
            "mahlzeitenplan",
            "planification",
            "給餌スケジュール",
            "جدول",
        )
    )
    app_control = bool(
        re.search(r"\bapp\b|\bwifi\b|wi-fi|远程|手机|スマートフォン|تطبيق|application", lower)
    )
    anti_jam = any(
        keyword in lower
        for keyword in ("防卡", "卡粮", "anti-jam", "anti jam", "low-jam", "jam", "verstopfung", "bourrage", "詰まり", "انسداد")
    )
    pet_safe_materials = any(
        keyword in lower
        for keyword in ("宠物接触", "pet-contact", "pet contact", "bpa", "304", "食品级", "food-grade", "food grade", "stainless", "不锈钢")
    )
    easy_clean = any(
        keyword in lower
        for keyword in ("可拆洗", "易清洁", "easy to clean", "easy-clean", "dishwasher", "abnehmbar", "amovible", "取り外し", "قابل للفصل")
    )
    dual_power = any(
        keyword in lower
        for keyword in ("双电源", "备用电池", "backup battery", "backup batteries", "dual power", "power cut", "notstrom", "pile de secours", "予備電池", "بطاريات احتياطية")
    )
    capacity_ml = float(capacity_match.group(1)) if capacity_match else None
    if capacity_ml is None and capacity_liter_match:
        capacity_ml = float(capacity_liter_match.group(1)) * 1000
    return {
        "solar": solar,
        "usb_c": usb_c,
        "ip_rating": f"IP{ip_match.group(1).upper()}" if ip_match else None,
        "water_resistant": water_resistant,
        "battery": battery,
        "battery_mah": int(battery_match.group(1)) if battery_match else None,
        "light_modes": modes_flag,
        "modes_count": modes_count,
        "brightness_lm": int(brightness_match.group(1)) if brightness_match else None,
        "capacity_ml": capacity_ml,
        "feed_schedule": feed_schedule,
        "app_control": app_control,
        "anti_jam": anti_jam,
        "pet_safe_materials": pet_safe_materials,
        "easy_clean": easy_clean,
        "dual_power": dual_power,
        "leakproof": any(keyword in lower for keyword in ("防漏", "leakproof", "leak-proof", "leak proof", "auslaufsicher", "étanche", "漏れにくい")),
        "food_grade": any(keyword in lower for keyword in ("食品级", "food grade", "food-grade", "food contact", "lebensmittelecht", "食品接触")),
        "quiet": any(keyword in lower for keyword in ("静音", "quiet", "silent", "leise", "silencieux")),
        "portable": any(keyword in lower for keyword in ("便携", "portable", "tragbar", "軽量", "lightweight", "léger")),
        "materials": _detect_materials(context),
    }


def build_features(
    product_name: str,
    product_desc: str,
    language: str,
    dataset: dict[str, Any] | None = None,
) -> list[Feature]:
    data = dataset or extract_feature_data(product_name, product_desc)
    copy = FEATURE_COPY.get(language, FEATURE_COPY["en"])
    available: dict[str, bool] = {
        "feed_schedule": bool(data["feed_schedule"]),
        "app_control": bool(data["app_control"]),
        "anti_jam": bool(data["anti_jam"]),
        "pet_safe_materials": bool(data["pet_safe_materials"]),
        "easy_clean": bool(data["easy_clean"]),
        "dual_power": bool(data["dual_power"]),
        "solar": bool(data["solar"]),
        "ip": bool(data["ip_rating"] or data["water_resistant"]),
        "usb_c": bool(data["usb_c"]),
        "modes": bool(data["light_modes"]),
        "battery": bool(data["battery"]),
        "brightness": bool(data["brightness_lm"]),
        "capacity": bool(data["capacity_ml"]),
        "leakproof": bool(data["leakproof"]),
        "food_grade": bool(data["food_grade"]),
        "quiet": bool(data["quiet"]),
        "portable": bool(data["portable"]),
    }
    features: list[Feature] = []
    for code in FEATURE_ORDER:
        if len(features) >= 4:
            break
        if not available.get(code):
            continue
        entry = copy.get(code)
        if not entry:
            continue
        features.append(Feature(code=code, title=entry["title"], description=entry["description"]))
    if len(features) < 3:
        for title, description in GENERIC_FEATURES.get(language, GENERIC_FEATURES["en"]):
            if len(features) >= 3:
                break
            if all(existing.title != title for existing in features):
                features.append(Feature(code="generic", title=title, description=description))
    return features


def _role_for_product(category: str, product_name: str, product_desc: str) -> str:
    context = f"{product_name} {product_desc}".lower()
    is_light = any(keyword in context for keyword in ("灯", "lamp", "lantern", "light", "campinglight"))
    if category == "outdoor" and is_light:
        return "lighting_outdoor"
    if category == "pet" and any(keyword in context for keyword in ("喂食", "feeder", "futterautomat", "給餌", "مغذي")):
        return "pet_feeder"
    if category == "pet" and any(keyword in context for keyword in ("饮水", "water bottle", "trinkflasche", "給水", "ماء")):
        return "pet_water"
    if category == "outdoor":
        return "outdoor"
    if category == "pet":
        return "pet"
    return "default"


def _use_case_family(role: str) -> str:
    if role in {"lighting_outdoor", "outdoor"}:
        return "outdoor"
    if role == "pet_feeder":
        return "pet_feeder"
    if role in {"pet_water", "pet"}:
        return "pet"
    return "default"


def _build_specs(
    *,
    data: dict[str, Any],
    language: str,
    weight_kg: float,
    product_name: str,
    use_cases: list[str],
    category_label: str,
) -> list[tuple[str, str]]:
    ui = UI_COPY.get(language, UI_COPY["en"])
    rows: list[tuple[str, str]] = [
        (ui["weight"], format_weight(weight_kg, language)),
    ]
    ip_rating = data.get("ip_rating")
    if ip_rating or data.get("water_resistant"):
        ip_label = ip_rating
        if not ip_label:
            feature = FEATURE_COPY.get(language, FEATURE_COPY["en"]).get("ip", {})
            ip_label = feature.get("title", "")
        if ip_label:
            rows.append((ui["protection"], str(ip_label)))
    charging_parts: list[str] = []
    if data.get("solar"):
        charging_parts.append(CHARGING_LABELS.get(language, CHARGING_LABELS["en"])["solar"])
    if data.get("usb_c"):
        charging_parts.append(CHARGING_LABELS.get(language, CHARGING_LABELS["en"])["usb_c"])
    if charging_parts:
        rows.append((ui["charging"], " / ".join(charging_parts)))
    if data.get("battery_mah"):
        rows.append((ui["battery"], f"{_localized_number(data['battery_mah'], language)} mAh"))
    elif data.get("battery"):
        rows.append((ui["battery"], ui["integrated_short"]))
    if data.get("light_modes"):
        modes_value = (
            _localized_number(data["modes_count"], language)
            if data.get("modes_count")
            else ui["multiple_modes"]
        )
        rows.append((ui["modes"], modes_value))
    if data.get("brightness_lm"):
        rows.append((ui["brightness"], f"{_localized_number(data['brightness_lm'], language)} lm"))
    if data.get("capacity_ml"):
        rows.append((ui["capacity"], f"{_localized_number(data['capacity_ml'], language, 0 if float(data['capacity_ml']).is_integer() else 1)} ml"))
    material_names = MATERIAL_NAMES.get(language, MATERIAL_NAMES["en"])
    materials = data.get("materials") or []
    if materials:
        rows.append((ui["material"], ", ".join(material_names.get(code, code) for code in materials)))
    rows.append((ui["use_case"], ", ".join(use_cases[:3])))
    rows.append((ui["in_box"], f"1 × {product_name}"))
    rows.append((ui["category"], category_label))
    return rows


def build_page_copy(
    *,
    product_name: str,
    product_desc: str,
    country: str,
    category: str,
    channel: str,
    price_value: float,
    currency: str,
    weight_kg: float,
    data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    language = language_for_country(country)
    meta = LANGUAGE_META.get(language, LANGUAGE_META["en"])
    localized_name = localize_product_name(product_name, language)
    localized_category = CATEGORY_LABELS_LOCALIZED.get(language, CATEGORY_LABELS_LOCALIZED["en"]).get(
        category, CATEGORY_LABELS_LOCALIZED.get(language, {}).get("general", category)
    )
    dataset = data or extract_feature_data(product_name, product_desc)
    features = build_features(product_name, product_desc, language, dataset)
    role = _role_for_product(category, product_name, product_desc)
    hero_title = HERO_TITLES.get(language, HERO_TITLES["en"]).get(role) or HERO_TITLES.get(language, HERO_TITLES["en"])["default"]
    use_case_map = USE_CASES.get(language, USE_CASES["en"])
    use_cases = (
        use_case_map.get(_use_case_family(role))
        or use_case_map.get("pet")
        or use_case_map.get("default", [])
    )
    ui = UI_COPY.get(language, UI_COPY["en"])
    is_b2b = channel == "B2B询盘"
    spec_rows = _build_specs(
        data=dataset,
        language=language,
        weight_kg=weight_kg,
        product_name=localized_name,
        use_cases=use_cases,
        category_label=localized_category,
    )
    return {
        "language": language,
        "language_name": meta["name"],
        "html_lang": meta["html_lang"],
        "direction": meta["dir"],
        "country": country,
        "country_localized": COUNTRY_NAMES_LOCALIZED.get(language, {}).get(country, country),
        "category": category,
        "category_label": localized_category,
        "product_name": localized_name,
        "original_product_name": product_name,
        "product_desc": product_desc,
        "hero_role": role,
        "hero_title": hero_title,
        "features": features,
        "feature_titles": [feature.title for feature in features],
        "spec_rows": spec_rows,
        "use_cases": use_cases,
        "ui": ui,
        "faq": list(ui.get("faq") or []),
        "trust_items": [
            ui["trust_payment"],
            ui["trust_returns"],
            ui["trust_docs"],
            ui["trust_support"],
        ],
        "price_value": price_value,
        "currency": currency,
        "price_display": format_local_price(price_value, currency, language),
        "price_note": ui["price_note_b2b"] if is_b2b else ui["price_note_b2c"],
        "cta": ui["cta_b2b"] if is_b2b else ui["cta_b2c"],
        "secondary_cta": ui["secondary_cta"],
        "channel": channel,
        "is_b2b": is_b2b,
        "feature_data": dataset,
    }


# ---------------------------------------------------------------------------
# 社媒内容模板
# ---------------------------------------------------------------------------

MARKETING_COPY: dict[str, dict[str, Any]] = {
    "de": {
        "time": "Zeit",
        "visual": "Bild",
        "voiceover": "Text / Voiceover",
        "board_titles": ["Board A · Problem → Lösung", "Board B · Szenario → Beweis"],
        "visual_hook": "Nahaufnahme: {name} in einer typischen Nutzungssituation",
        "visual_feature": "Detailaufnahme: {feature}",
        "visual_feature_named": "Detailaufnahme: {feature} bei {name}",
        "visual_use": "{use_case}: {name} im Einsatz",
        "visual_offer": "Preis {price} und Button einblenden",
        "hooks": {
            "lighting_outdoor": ["Kein Strom? Kein Problem.", "Licht, das mitkommt.", "Für die Nacht draußen gemacht."],
            "pet_water": ["Frisches Wasser unterwegs.", "Nie wieder nach Wasser suchen.", "Für jeden Spaziergang."],
            "pet_feeder": ["Der 7-Uhr-Brunch? Schon erledigt.", "Langer Arbeitstag – Fütterungszeit bleibt im Plan.", "Ein ruhigerer Alltag für dich und dein Tier."],
            "default": ["So sieht {name} im Alltag aus.", "Ein Detail, das den Unterschied macht.", "Drei Gründe für {name}."],
        },
        "social_templates": [
            "{name} – {feature1}. {feature2}. {use_case}. {price_note}. {cta}",
            "{use_case}: {name} mit {feature1} und {feature2}. {cta} – Link im Profil.",
        ],
        "ad_templates": [
            "{name} – {feature1} und {feature2}",
            "Für {use_case}: {name} mit {feature1}",
            "{feature1} + {feature2} – {name}",
            "{name}: {feature3} für {use_case}",
            "{price} – {name} ansehen",
        ],
        "hashtags": {
            "lighting_outdoor": "#Camping #Outdoor #Zelt #Wohnmobil",
            "pet_water": "#UnterwegsMitHund #Tierbedarf #Camping",
            "pet_feeder": "#Haustierliebe #SmartHomeFürTiere #Fütterungszeit #PetTech",
            "default": "#Produktdesign #Alltag #Neu",
        },
    },
    "en": {
        "time": "Time",
        "visual": "Visual",
        "voiceover": "Voiceover",
        "board_titles": ["Board A · Problem → Solution", "Board B · Scene → Proof"],
        "visual_hook": "Close-up of {name} in a typical real-world scene",
        "visual_feature": "Detail shot: {feature}",
        "visual_feature_named": "Detail shot: {feature} on {name}",
        "visual_use": "{use_case}: {name} in use",
        "visual_offer": "Show price {price} and CTA",
        "hooks": {
            "lighting_outdoor": ["No outlet? No problem.", "Light that comes with you.", "Built for nights outside."],
            "pet_water": ["Fresh water on the go.", "Never hunt for water again.", "Made for every walk."],
            "pet_feeder": ["The 7 a.m. breakfast? Already handled.", "Long day at work. Dinner still lands on schedule.", "A calmer routine for you and your pet."],
            "default": ["This is {name} in everyday use.", "One detail that makes a difference.", "Three reasons to consider {name}."],
        },
        "social_templates": [
            "{name} – {feature1}. {feature2}. {use_case}. {price_note}. {cta}",
            "{use_case}: {name} with {feature1} and {feature2}. {cta} – link in bio.",
        ],
        "ad_templates": [
            "{name} – {feature1} and {feature2}",
            "For {use_case}: {name} with {feature1}",
            "{feature1} + {feature2} – {name}",
            "{name}: {feature3} for {use_case}",
            "{price} – see {name}",
        ],
        "hashtags": {
            "lighting_outdoor": "#Camping #Outdoor #TentLife #RVLife",
            "pet_water": "#DogWalks #PetSupplies #CampingWithDogs",
            "pet_feeder": "#PetParentLife #SmartPetHome #DinnerOnTime #PetTech",
            "default": "#ProductDesign #EverydayUse #New",
        },
    },
    "ja": {
        "time": "時間",
        "visual": "画面",
        "voiceover": "セリフ / テロップ",
        "board_titles": ["ボードA・課題→解決", "ボードB・シーン→証拠"],
        "visual_hook": "{name}を実際の使用シーンでクローズアップ",
        "visual_feature": "細部のアップ：{feature}",
        "visual_feature_named": "{name}の細部：{feature}",
        "visual_use": "{use_case}で使う{name}",
        "visual_offer": "価格 {price} とボタンを表示",
        "hooks": {
            "lighting_outdoor": ["電源のない夜にも、安心の明かり。", "光を、持ち歩こう。", "夜のアウトドアのために。"],
            "pet_water": ["外出先でも新鮮な水を。", "お水の心配をなくす。", "毎日の散歩に。"],
            "pet_feeder": ["朝7時のごはんも、もう安心。", "仕事が長引く日も、ごはんは時間どおりに。", "あなたもペットも、落ち着いた毎日を。"],
            "default": ["{name}の普段使い。", "小さな違いが、使い心地を変える。", "{name}の理由を3つ。"],
        },
        "social_templates": [
            "{name} – {feature1}。{feature2}。{use_case}に。{price_note}。{cta}",
            "{use_case}に：{name}。{feature1}と{feature2}を備えています。{cta}はプロフィールのリンクから。",
        ],
        "ad_templates": [
            "{name} – {feature1}と{feature2}",
            "{use_case}に：{feature1}を備えた{name}",
            "{feature1}＋{feature2} – {name}",
            "{name}：{use_case}のための{feature3}",
            "{price} – {name}を見る",
        ],
        "hashtags": {
            "lighting_outdoor": "#キャンプ #アウトドア #テント #車中泊",
            "pet_water": "#ペット #お散歩 #キャンプ",
            "pet_feeder": "#ペットとの暮らし #スマートペット #給餌時間 #PetTech",
            "default": "#プロダクトデザイン #日常 #新作",
        },
    },
    "ar": {
        "time": "الوقت",
        "visual": "المشهد",
        "voiceover": "النص / التعليق",
        "board_titles": ["اللوحة أ · مشكلة ← حل", "اللوحة ب · موقف ← دليل"],
        "visual_hook": "لقطة قريبة لـ {name} في سياق استخدام واقعي",
        "visual_feature": "لقطة تفصيلية: {feature}",
        "visual_feature_named": "لقطة تفصيلية: {feature} في {name}",
        "visual_use": "{use_case}: {name} أثناء الاستخدام",
        "visual_offer": "إظهار السعر {price} وزر الإجراء",
        "hooks": {
            "lighting_outdoor": ["بدون كهرباء؟ لا مشكلة.", "ضوء يرافقك أينما ذهبت.", "مصمم لليالي الخارجية."],
            "pet_water": ["ماء نقي أثناء التنزه.", "لا داعي للبحث عن الماء.", "مناسب لكل نزهة."],
            "pet_feeder": ["وجبة الصباح في السابعة؟ تم ترتيبها.", "يوم عمل طويل، والوجبة تبقى في موعدها.", "روتين أهدأ لك ولحيوانك الأليف."],
            "default": ["هكذا يبدو {name} في الاستخدام اليومي.", "تفصيلة تصنع الفرق.", "ثلاثة أسباب لاختيار {name}."],
        },
        "social_templates": [
            "{name} – {feature1}. {feature2}. {use_case}. {price_note}. {cta}",
            "{use_case}: {name} مع {feature1} و{feature2}. {cta} – الرابط في الملف الشخصي.",
        ],
        "ad_templates": [
            "{name} – {feature1} و{feature2}",
            "لـ {use_case}: {name} مع {feature1}",
            "{feature1} + {feature2} – {name}",
            "{name}: {feature3} من أجل {use_case}",
            "{price} – شاهد {name}",
        ],
        "hashtags": {
            "lighting_outdoor": "#تخييم #أنشطة_خارجية #خيمة #رحلات",
            "pet_water": "#حيوانات_أليفة #نزهة #تخييم",
            "pet_feeder": "#حياة_الحيوانات_الأليفة #منزل_ذكي #وقت_الوجبة #PetTech",
            "default": "#تصميم_منتج #استخدام_يومي #جديد",
        },
    },
    "fr": {
        "time": "Temps",
        "visual": "Visuel",
        "voiceover": "Texte / voix off",
        "board_titles": ["Board A · Problème → Solution", "Board B · Scène → Preuve"],
        "visual_hook": "Gros plan sur {name} dans une situation d'usage réelle",
        "visual_feature": "Plan détaillé : {feature}",
        "visual_feature_named": "Plan détaillé : {feature} sur {name}",
        "visual_use": "{use_case} : {name} en situation",
        "visual_offer": "Afficher le prix {price} et le bouton",
        "hooks": {
            "lighting_outdoor": ["Pas de prise ? Pas de problème.", "La lumière qui vous accompagne.", "Pensé pour les nuits dehors."],
            "pet_water": ["De l'eau fraîche en balade.", "Ne cherchez plus d'eau.", "Pour chaque promenade."],
            "pet_feeder": ["Le petit-déjeuner de 7 h ? C'est déjà réglé.", "Longue journée de travail, repas toujours à l'heure.", "Une routine plus sereine pour vous et votre animal."],
            "default": ["{name} au quotidien.", "Un détail qui change tout.", "Trois raisons de choisir {name}."],
        },
        "social_templates": [
            "{name} – {feature1}. {feature2}. {use_case}. {price_note}. {cta}",
            "{use_case} : {name} avec {feature1} et {feature2}. {cta} – lien en bio.",
        ],
        "ad_templates": [
            "{name} – {feature1} et {feature2}",
            "Pour {use_case} : {name} avec {feature1}",
            "{feature1} + {feature2} – {name}",
            "{name} : {feature3} pour {use_case}",
            "{price} – découvrir {name}",
        ],
        "hashtags": {
            "lighting_outdoor": "#Camping #PleinAir #Tente #VanLife",
            "pet_water": "#BaladeChien #Animalerie #Camping",
            "pet_feeder": "#VieAvecAnimal #MaisonConnectée #RepasÀLHeure #PetTech",
            "default": "#DesignProduit #Quotidien #Nouveauté",
        },
    },
}

MARKETING_ROLE_ALIASES = {
    "lighting_outdoor": "lighting_outdoor",
    "outdoor": "lighting_outdoor",
    "pet_water": "pet_water",
    "pet_feeder": "pet_feeder",
    "pet": "pet_water",
    "default": "default",
}

LINKEDIN_POST_TEMPLATES: dict[str, str] = {
    "de": "{name} für Fachhändler und DTC-Teams: {feature1} und {feature2}. Wir stellen Spezifikationen, Konformitätsunterlagen und Staffelpreise für 100 / 500 / 1.000 Stück bereit. {cta} oder schreiben Sie uns für das B2B-Dossier.",
    "en": "{name} for retail and DTC teams: {feature1} and {feature2}. We share specs, compliance documents and tier pricing for 100 / 500 / 1,000 units. {cta} or message us for the B2B dossier.",
    "ja": "小売・DTCチーム向け {name}：{feature1}、{feature2}。仕様書、適合性書類、100 / 500 / 1,000個の段階価格をご用意しています。{cta}、またはお問い合わせください。",
    "ar": "{name} لفرق التجزئة والتوزيع: {feature1} و{feature2}. نوفر المواصفات ووثائق المطابقة والأسعار حسب الكمية 100 / 500 / 1,000 قطعة. {cta} أو راسلنا للحصول على ملف B2B.",
    "fr": "{name} pour les équipes retail et DTC : {feature1} et {feature2}. Nous partageons les spécifications, les documents de conformité et les prix dégressifs pour 100 / 500 / 1 000 unités. {cta} ou écrivez-nous pour le dossier B2B.",
}

B2B_HASHTAGS: dict[str, str] = {
    "de": "#B2B #Großhandel #Beschaffung",
    "en": "#B2B #Wholesale #Sourcing",
    "ja": "#B2B #卸売 #仕入れ",
    "ar": "#B2B #جملة #توريد",
    "fr": "#B2B #Grossiste #Approvisionnement",
}

KEYWORD_MODIFIERS: dict[str, list[str]] = {
    "de": ["kaufen", "Großhandel", "B2B Lieferant", "Test", "Vergleich", "Angebot"],
    "en": ["buy", "wholesale", "bulk", "supplier", "for sale", "review"],
    "ja": ["購入", "卸売", "B2B 仕入れ", "レビュー", "比較", "見積"],
    "ar": ["شراء", "جملة", "مورد B2B", "مراجعة", "مقارنة", "عرض سعر"],
    "fr": ["acheter", "grossiste", "fournisseur B2B", "avis", "comparatif", "devis"],
}

KEYWORD_NEGATIVES: dict[str, list[str]] = {
    "de": ["billig", "kostenlos", "gebraucht", "Second Hand", "Anleitung", "Reparatur", "Jobs"],
    "en": ["cheap", "free", "used", "second hand", "manual", "repair", "jobs"],
    "ja": ["安い", "無料", "中古", "説明書", "修理", "求人"],
    "ar": ["رخيص", "مجاني", "مستعمل", "يدوي", "إصلاح", "وظائف"],
    "fr": ["pas cher", "gratuit", "occasion", "seconde main", "manuel", "réparation", "emplois"],
}

# 首单冷启动触达话术（target language）。{contact} 默认用当地通用的采购称呼；
# 发送前替换 [Name]/[Company] 等签名占位，并确认对方所在市场的邮件营销规则。
OUTREACH_COPY: dict[str, dict[str, str]] = {
    "de": {
        "contact_placeholder": "Einkaufsteam",
        "email_subject": "{name} für Händler in {market} – Datenblatt, Konformität und Staffelpreise",
        "email_body": (
            "Guten Tag {contact},\n\n"
            "ich bin [Name] von [Company]. Wir stellen {name} her und öffnen gerade eine begrenzte Zahl von "
            "Erstbestell-Partnerschaften mit Händlern und Distributoren in {market}.\n\n"
            "Warum es zu Ihrem Sortiment passen könnte: {feature1} und {feature2}. Hauptanwendungsfall: {use_case}. "
            "Datenblatt und Konformitätsunterlagen senden wir Ihnen gerne zur Prüfung.\n\n"
            "Erstbestell-Konditionen: 100 / 500 / 1.000 Stück; unverbindliche Preisansage {price} ({price_note}). "
            "Zahlung: {payment_terms}. Lieferzeit: {lead_time}. Angebotsgültigkeit: {validity}.\n\n"
            "Passt ein 15-minütiges Gespräch nächste Woche? Oder antworten Sie einfach mit Zielmenge, "
            "Bestimmungshafen und benötigten Unterlagen; ein angepasstes Angebot erhalten Sie innerhalb eines Werktags.\n\n"
            "Mit freundlichen Grüßen\n{signature}"
        ),
        "linkedin": (
            "Guten Tag {contact} – ich bin [Name] von [Company]. Wir stellen {name} her: {feature1} und {feature2}. "
            "Wir wählen eine kleine Gruppe von Handels- und Distributionspartnern in {market}. "
            "Passt ein 15-minütiges Gespräch? Ich sende Datenblatt, Konformitätsunterlagen und Staffelpreise "
            "für 100 / 500 / 1.000 Stück – ohne allgemeine Präsentationsfolien."
        ),
        "creator": (
            "Guten Tag {contact} – wir laden einige Creator in {market} ein, {name} in der Praxis zu testen. "
            "Hauptszenario: {use_case}. Wir stellen Muster, Produktfakten und klare Hinweise zur Kennzeichnung von Werbung; "
            "bezahlte Kooperation oder Affiliate-Konditionen klären wir nach Ihrer Produktprüfung. "
            "Senden wir Ihnen die einseitige Übersicht?"
        ),
        "followup": (
            "Guten Tag {contact}, kurze Nachfrage zu {name}. Ich sende Ihnen gerne Datenblatt, "
            "Konformitätsunterlagen und die 100-Stück-Preisreferenz ({price}). "
            "Würde ein Muster oder ein 15-minütiges Gespräch diese Woche helfen? "
            "Wenn der Zeitpunkt nicht passt, sagen Sie es uns und wir pausieren die Ansprache."
        ),
    },
    "en": {
        "contact_placeholder": "Purchasing Team",
        "email_subject": "{name} for retailers in {market} — specs, compliance and tier pricing",
        "email_body": (
            "Dear {contact},\n\n"
            "I am [Name] from [Company]. We make {name} and are opening a limited number of first-order "
            "partnerships with retailers and distributors in {market}.\n\n"
            "Why it may fit your range: {feature1} and {feature2}. Main use case: {use_case}. "
            "We can share the spec sheet and compliance file for your review.\n\n"
            "First-order terms: 100 / 500 / 1,000 units; reference retail {price} ({price_note}). "
            "Payment: {payment_terms}. Lead time: {lead_time}. Offer validity: {validity}.\n\n"
            "Would a 15-minute call next week work? If easier, reply with your target quantity, "
            "destination port and required documents; I will send a tailored quotation within one business day.\n\n"
            "Best regards,\n{signature}"
        ),
        "linkedin": (
            "Hi {contact} — I am [Name] from [Company]. We make {name}: {feature1} and {feature2}. "
            "We are choosing a small group of retail and distribution partners in {market}. "
            "Open to a 15-minute intro? I can send the spec sheet, compliance file and 100 / 500 / 1,000 tier pricing — "
            "no generic deck."
        ),
        "creator": (
            "Hi {contact} — we are inviting a few {market} creators to test {name} in real use. "
            "Main scenario: {use_case}. We provide a sample, product facts and clear ad-disclosure guidance; "
            "paid collaboration or affiliate terms can be agreed after you see it. Want the one-page brief?"
        ),
        "followup": (
            "Hi {contact}, a quick follow-up on {name}. I can send the spec sheet, compliance file and the "
            "100-unit reference price ({price}). Would a sample or a 15-minute call this week help? "
            "If timing is not right, tell me and I will pause the outreach."
        ),
    },
    "ja": {
        "contact_placeholder": "購買担当",
        "email_subject": "{name} のご案内（{market}）— 仕様書・適合性書類・段階価格",
        "email_body": (
            "{contact} 様\n\n"
            "[会社名]の[名前]と申します。{name}を製造しており、{market}の小売店・販売代理店と初回注文の提携先を少数募集しています。\n\n"
            "貴社の品揃えに合いそうな点：{feature1}、{feature2}。主な利用場面は{use_case}です。"
            "仕様書と適合性書類はご確認用に共有できます。\n\n"
            "初回条件：100 / 500 / 1,000個、参考小売価格 {price}（{price_note}）。"
            "お支払い：{payment_terms}。納期：{lead_time}。見積有効期限：{validity}。\n\n"
            "来週15分ほどお話しできませんか？難しい場合は、目標数量・仕向港・必要書類を返信ください。"
            "1営業日以内に個別見積をお送りします。\n\n"
            "よろしくお願いいたします。\n{signature}"
        ),
        "linkedin": (
            "{contact} 様、[会社名]の[名前]です。{name}（{feature1}、{feature2}）を製造し、"
            "{market}で小売・販売パートナーを少数募集しています。15分ほどお話しできませんか？"
            "仕様書・適合性書類・100 / 500 / 1,000個の段階価格を送付します。"
        ),
        "creator": (
            "{contact} 様、{market}のクリエイター数名に{name}を実使用で試していただきたいと考えています。"
            "主な場面：{use_case}。サンプル、製品情報、広告表記の注意事項をご用意します。"
            "有償コラボ・アフィリエイト条件は商品確認後に相談可能です。1ページの概要をお送りしますか？"
        ),
        "followup": (
            "{contact} 様、{name}について先日のご案内のフォローです。仕様書、適合性書類、100個の参考価格（{price}）を"
            "お送りできます。サンプルまたは今週15分のオンライン面談はいかがでしょうか。"
            "ご都合が悪ければ、一旦ご案内を止めます。"
        ),
    },
    "ar": {
        "contact_placeholder": "فريق المشتريات",
        "email_subject": "{name} لتجار التجزئة في {market} — المواصفات والامتثال والأسعار حسب الكمية",
        "email_body": (
            "مرحبًا {contact}،\n\n"
            "أنا [الاسم] من [الشركة]. نصنع {name} ونفتح عددًا محدودًا من شراكات الطلب الأول مع تجار التجزئة "
            "والموزعين في {market}.\n\n"
            "لماذا قد يناسب تشكيلتكم: {feature1} و{feature2}. الاستخدام الرئيسي: {use_case}. "
            "يمكننا مشاركة ورقة المواصفات وملف الامتثال للمراجعة.\n\n"
            "شروط الطلب الأول: 100 / 500 / 1,000 قطعة؛ السعر المرجعي للتجزئة {price} ({price_note}). "
            "الدفع: {payment_terms}. مدة التسليم: {lead_time}. صلاحية العرض: {validity}.\n\n"
            "هل يناسبكم اتصال قصير لمدة 15 دقيقة الأسبوع المقبل؟ أو أرسلوا الكمية المطلوبة وميناء الوصول "
            "والمستندات المطلوبة؛ سنرسل عرضًا مخصصًا خلال يوم عمل واحد.\n\n"
            "مع التحية،\n{signature}"
        ),
        "linkedin": (
            "مرحبًا {contact} — أنا [الاسم] من [الشركة]. نصنع {name}: {feature1} و{feature2}. "
            "نختار عددًا محدودًا من شركاء التجزئة والتوزيع في {market}. هل يناسبكم اتصال 15 دقيقة؟ "
            "أرسل المواصفات وملفات الامتثال والأسعار 100 / 500 / 1,000 قطعة."
        ),
        "creator": (
            "مرحبًا {contact} — ندعو عددًا محدودًا من صنّاع المحتوى في {market} لتجربة {name} في الاستخدام الواقعي. "
            "السيناريو الرئيسي: {use_case}. نوفر عينة ومعلومات المنتج وإرشادات الإفصاح الإعلاني؛ "
            "يمكن الاتفاق على تعاون مدفوع أو عمولة بعد مشاهدة المنتج. هل أرسل لك ملخصًا من صفحة واحدة؟"
        ),
        "followup": (
            "مرحبًا {contact}، متابعة سريعة بخصوص {name}. يمكنني إرسال ورقة المواصفات وملف الامتثال "
            "وسعر مرجعي لـ 100 قطعة ({price}). هل تفيد عينة أو اتصال 15 دقيقة هذا الأسبوع؟ "
            "إن لم يكن الوقت مناسبًا فأخبرني وسأتوقف عن المتابعة."
        ),
    },
    "fr": {
        "contact_placeholder": "Service achats",
        "email_subject": "{name} pour les distributeurs et détaillants en {market} — fiche technique, conformité et prix dégressifs",
        "email_body": (
            "Bonjour {contact},\n\n"
            "Je suis [Nom] de [Société]. Nous fabriquons {name} et ouvrons un nombre limité de partenariats "
            "de première commande avec des détaillants et distributeurs en {market}.\n\n"
            "Pourquoi cela peut compléter votre assortiment : {feature1} et {feature2}. "
            "Cas d'usage principal : {use_case}. Nous pouvons partager la fiche technique et le dossier de conformité.\n\n"
            "Conditions de première commande : 100 / 500 / 1 000 unités ; référence retail {price} ({price_note}). "
            "Paiement : {payment_terms}. Délai : {lead_time}. Validité de l'offre : {validity}.\n\n"
            "Un échange de 15 minutes la semaine prochaine vous conviendrait-il ? Sinon, répondez avec la quantité cible, "
            "le port de destination et les documents requis ; nous enverrons une offre adaptée sous un jour ouvré.\n\n"
            "Cordialement,\n{signature}"
        ),
        "linkedin": (
            "Bonjour {contact} — je suis [Nom] de [Société]. Nous fabriquons {name} : {feature1} et {feature2}. "
            "Nous sélectionnons quelques partenaires retail et distribution en {market}. Un échange de 15 minutes ? "
            "Je peux envoyer les spécifications, les documents de conformité et les prix 100 / 500 / 1 000 unités, "
            "sans présentation générique."
        ),
        "creator": (
            "Bonjour {contact} — nous invitons quelques créateurs en {market} à tester {name} en situation réelle. "
            "Scénario principal : {use_case}. Nous fournissons un échantillon, les faits produit et des consignes "
            "de mention publicitaire ; collaboration rémunérée ou affiliation à convenir après réception. "
            "Je vous envoie la fiche d'une page ?"
        ),
        "followup": (
            "Bonjour {contact}, petit suivi au sujet de {name}. Je peux envoyer la fiche technique, "
            "le dossier de conformité et le prix de référence pour 100 unités ({price}). "
            "Un échantillon ou 15 minutes cette semaine vous aideraient-ils ? Si le moment n'est pas opportun, "
            "dites-le-moi et je suspends la relance."
        ),
    },
}


def build_marketing_creatives(
    *,
    language: str,
    role: str,
    product_name: str,
    features: list[Feature],
    use_cases: list[str],
    price_display: str,
    price_note: str,
    cta: str,
    country: str = "",
    category_label: str = "",
) -> dict[str, Any]:
    copy = MARKETING_COPY.get(language, MARKETING_COPY["en"])
    terms = COMMERCIAL_TERMS.get(language, COMMERCIAL_TERMS["en"])
    outreach_copy = OUTREACH_COPY.get(language, OUTREACH_COPY["en"])
    market_label = COUNTRY_NAMES_LOCALIZED.get(language, {}).get(country, country) if country else country
    if len(features) < 4:
        features = [*features, *[Feature("generic", *pair) for pair in GENERIC_FEATURES.get(language, GENERIC_FEATURES["en"])]][:4]
    role_key = MARKETING_ROLE_ALIASES.get(role, "default")
    hooks = copy["hooks"].get(role_key) or copy["hooks"]["default"]
    feature_titles = [feature.title for feature in features]
    values = {
        "name": product_name,
        "price": price_display,
        "price_note": price_note,
        "cta": cta,
        "feature1": feature_titles[0] if feature_titles else "",
        "feature2": feature_titles[1] if len(feature_titles) > 1 else "",
        "feature3": feature_titles[2] if len(feature_titles) > 2 else "",
        "feature4": feature_titles[3] if len(feature_titles) > 3 else "",
        "use1": use_cases[0] if use_cases else "",
        "use2": use_cases[1] if len(use_cases) > 1 else "",
        "use_case": use_cases[0] if use_cases else "",
        "market": market_label or "your market",
        "payment_terms": terms["payment_terms"],
        "lead_time": terms["lead_time"],
        "validity": terms["validity"],
        "signature": terms["signature"],
        "contact": outreach_copy["contact_placeholder"],
    }
    hooks_filled = [hook.format_map(values) for hook in hooks]

    feature_desc_1 = features[0].description if features else ""
    feature_desc_2 = features[1].description if len(features) > 1 else feature_desc_1
    feature_desc_3 = features[2].description if len(features) > 2 else feature_desc_2
    feature_title_1 = features[0].title if features else ""
    feature_title_2 = features[1].title if len(features) > 1 else feature_title_1
    feature_title_3 = features[2].title if len(features) > 2 else feature_title_2
    use_case_1 = use_cases[0] if use_cases else ""
    use_case_2 = use_cases[1] if len(use_cases) > 1 else use_case_1

    visuals = {
        **values,
        "feature": feature_title_1,
    }
    visual_hook = copy["visual_hook"].format_map(visuals)
    visual_feature_1 = copy["visual_feature"].format_map({**visuals, "feature": feature_title_1})
    visual_feature_2 = copy["visual_feature"].format_map({**visuals, "feature": feature_title_2})
    visual_feature_3 = copy["visual_feature"].format_map({**visuals, "feature": feature_title_3})
    visual_use = copy["visual_use"].format_map({**visuals, "use_case": use_case_1})
    visual_offer = copy["visual_offer"].format_map(visuals)

    board_a = {
        "title": copy["board_titles"][0],
        "rows": [
            {"time": "0–3s", "visual": visual_hook, "voiceover": hooks_filled[0]},
            {"time": "3–8s", "visual": visual_feature_1, "voiceover": feature_desc_1},
            {"time": "8–13s", "visual": visual_feature_2, "voiceover": feature_desc_2},
            {"time": "13–17s", "visual": visual_offer, "voiceover": f"{price_note}. {cta}."},
        ],
    }
    board_b = {
        "title": copy["board_titles"][1],
        "rows": [
            {"time": "0–3s", "visual": copy["visual_hook"].format_map(visuals), "voiceover": hooks_filled[1]},
            {"time": "3–10s", "visual": visual_use, "voiceover": f"{feature_desc_3} {use_case_1}"},
            {"time": "10–15s", "visual": visual_feature_3, "voiceover": hooks_filled[2]},
            {"time": "15–20s", "visual": visual_offer, "voiceover": f"{use_case_2}. {cta}."},
        ],
    }
    social_posts = [
        template.format_map(values) for template in copy["social_templates"]
    ]
    ad_titles = [template.format_map(values) for template in copy["ad_templates"]]
    hashtags = copy["hashtags"].get(role_key) or copy["hashtags"]["default"]
    hashtag_list = hashtags.split()
    b2b_tags = B2B_HASHTAGS.get(language, B2B_HASHTAGS["en"])
    platform_posts = [
        {
            "platform": "TikTok",
            "length": "15–30 秒 · 竖屏",
            "body": f"{hooks_filled[0]} {feature_title_1}. {cta}.",
            "hashtags": " ".join(hashtag_list[:3]),
        },
        {
            "platform": "Instagram",
            "length": "3–5 行 · 场景图文",
            "body": social_posts[0],
            "hashtags": hashtags,
        },
        {
            "platform": "LinkedIn",
            "length": "B2B · 长句克制",
            "body": LINKEDIN_POST_TEMPLATES.get(language, LINKEDIN_POST_TEMPLATES["en"]).format_map(values),
            "hashtags": b2b_tags,
        },
        {
            "platform": "X",
            "length": "单条 · 一句卖点",
            "body": f"{feature_title_1} · {feature_title_2} — {product_name}. {price_display} {price_note}. {cta}.",
            "hashtags": " ".join(hashtag_list[:2]),
        },
        {
            "platform": "Pinterest",
            "length": "2–3 行 · 搜索型描述",
            "body": f"{use_case_1}: {product_name}. {feature_title_1}. {feature_title_2}. {price_display} {price_note}.",
            "hashtags": " ".join(hashtag_list[:4]),
        },
    ]
    channel_videos = [
        {
            "channel": "TikTok",
            "length": "15s · 竖屏快钩子",
            "goal": "3 秒留存 → 功能演示 → CTA",
            "rows": [
                ("0–2s", visual_hook, hooks_filled[0]),
                ("2–6s", visual_feature_1, feature_desc_1),
                ("6–10s", visual_feature_2, feature_desc_2),
                ("10–15s", visual_offer, f"{price_note}. {cta}."),
            ],
        },
        {
            "channel": "Instagram Reels",
            "length": "20s · 场景氛围",
            "goal": "场景共鸣 → 证据 → 收藏/主页点击",
            "rows": [
                ("0–3s", visual_hook, hooks_filled[1]),
                ("3–9s", visual_use, f"{use_case_1}. {feature_desc_3}"),
                ("9–15s", visual_feature_3, f"{feature_title_3}. {price_note}"),
                ("15–20s", visual_offer, f"{feature_title_2}. {cta}."),
            ],
        },
        {
            "channel": "YouTube Shorts",
            "length": "25–30s · 搜索型演示",
            "goal": "搜索意图 → 参数/使用证据 → 点击或询盘",
            "rows": [
                ("0–3s", visual_hook, hooks_filled[2]),
                ("3–9s", visual_feature_1, feature_desc_1),
                ("9–16s", visual_feature_2, f"{feature_desc_2} {use_case_1}."),
                ("16–23s", visual_feature_3, f"{feature_title_3}. {feature_desc_3}"),
                ("23–30s", visual_offer, f"{price_display}. {price_note}. {cta}."),
            ],
        },
        {
            "channel": "独立站首屏 Silent Loop",
            "length": "6–8s · 静音循环",
            "goal": "首屏理解 → 继续浏览/询盘",
            "rows": [
                ("0–2s", visual_hook, hooks_filled[0]),
                ("2–5s", visual_feature_1, f"{feature_title_1}. {feature_title_2}."),
                ("5–8s", visual_offer, f"{price_display}. {cta}."),
            ],
        },
    ]
    modifiers = KEYWORD_MODIFIERS.get(language, KEYWORD_MODIFIERS["en"])
    core_keywords: list[str] = []
    for item in [product_name, category_label, *feature_titles[:4]]:
        candidate = str(item or "").strip()
        if candidate and candidate not in core_keywords:
            core_keywords.append(candidate)
    long_tail: list[str] = []
    for candidate in [
        *[f"{product_name} {title}" for title in feature_titles[:4]],
        *[f"{use_case} {product_name}" for use_case in use_cases[:2]],
        *[f"{product_name} {modifier}" for modifier in modifiers[:4]],
    ]:
        if candidate not in long_tail:
            long_tail.append(candidate)
    keywords = {
        "core": core_keywords[:8],
        "long_tail": long_tail[:12],
        "modifiers": modifiers,
        "negative": KEYWORD_NEGATIVES.get(language, KEYWORD_NEGATIVES["en"]),
    }
    outreach = {
        "contact": outreach_copy["contact_placeholder"],
        **{
            key: outreach_copy[key].format_map(values)
            for key in ("email_subject", "email_body", "linkedin", "creator", "followup")
        },
    }
    return {
        "hooks": hooks_filled,
        "storyboards": [board_a, board_b],
        "social_posts": social_posts,
        "ad_titles": ad_titles,
        "hashtags": hashtags,
        "platform_posts": platform_posts,
        "channel_videos": channel_videos,
        "keywords": keywords,
        "outreach": outreach,
        "labels": {
            "time": copy["time"],
            "visual": copy["visual"],
            "voiceover": copy["voiceover"],
        },
        "raw_hooks": hooks,
        "raw_social_templates": copy["social_templates"],
        "raw_ad_templates": copy["ad_templates"],
    }


# ---------------------------------------------------------------------------
# B2B 询盘 / 回复模板与商业条款
# ---------------------------------------------------------------------------

DEFAULT_BUYER_COMPANIES = {
    "de": ("Nordhafen Outdoor GmbH", "Einkaufsteam"),
    "en": ("North Harbor Outdoors LLC", "Purchasing Team"),
    "ja": ("ノースハーバーアウトドア株式会社", "購買担当"),
    "ar": ("شركة الميناء الشمالي للأنشطة الخارجية", "فريق المشتريات"),
    "fr": ("Nordhavn Plein Air SARL", "Service achats"),
}

COMMERCIAL_TERMS: dict[str, dict[str, str]] = {
    "de": {
        "lead_time": "ca. 15–20 Werktage nach Auftragsbestätigung und Anzahlung",
        "payment_terms": "30 % T/T Anzahlung, 70 % vor Versand; bei Erstbestellung volle Zahlung vor Versand",
        "validity": "14 Tage",
        "signature": "[Name], [Position]\n[Firmenname] · [E-Mail] · [Telefon]",
    },
    "en": {
        "lead_time": "approx. 15–20 working days after order confirmation and deposit",
        "payment_terms": "30% T/T deposit, 70% before shipment; full payment before shipment for first orders",
        "validity": "14 days",
        "signature": "[Name], [Title]\n[Company] · [Email] · [Phone]",
    },
    "ja": {
        "lead_time": "注文確定および前金入金後、約15～20営業日",
        "payment_terms": "T/T 前金30%、出荷前70%（初回注文は出荷前に全額）",
        "validity": "14日間",
        "signature": "[担当者名] / [役職]\n[会社名] · [メール] · [電話]",
    },
    "ar": {
        "lead_time": "حوالي 15–20 يوم عمل بعد تأكيد الطلب ودفع العربون",
        "payment_terms": "30% دفعة مقدمة عبر T/T، و70% قبل الشحن؛ يُسدد كامل المبلغ قبل الشحن للطلب الأول",
        "validity": "14 يومًا",
        "signature": "[الاسم]، [المسمى الوظيفي]\n[اسم الشركة] · [البريد الإلكتروني] · [الهاتف]",
    },
    "fr": {
        "lead_time": "environ 15 à 20 jours ouvrés après confirmation de commande et acompte",
        "payment_terms": "30 % d'acompte par T/T, 70 % avant expédition ; paiement intégral avant expédition pour une première commande",
        "validity": "14 jours",
        "signature": "[Nom], [Fonction]\n[Société] · [E-mail] · [Téléphone]",
    },
}

BUYER_INQUIRY_TEMPLATES: dict[str, dict[str, str]] = {
    "de": {
        "subject": "Anfrage: {product} – MOQ, CIF {port} und Konformitätsunterlagen",
        "body": (
            "Guten Tag,\n\n"
            "wir sind {company}, ein Händler für {category} in {country}. "
            "Wir prüfen die Aufnahme des Produkts {product} in unser Sortiment und bitten um:\n\n"
            "- MOQ und Staffelpreise für {quantities} Stück\n"
            "- CIF-{port}-Angebot\n"
            "- {docs}\n"
            "- Produktions- und Lieferzeit\n\n"
            "Bitte senden Sie uns Ihre Konditionen inklusive Zahlungsbedingungen.\n\n"
            "Mit freundlichen Grüßen\n{contact}"
        ),
    },
    "en": {
        "subject": "Inquiry: {product} – MOQ, CIF {port} and conformity documents",
        "body": (
            "Hello,\n\n"
            "We are {company}, a {category} retailer in {country}. "
            "We are reviewing {product} for our range and would appreciate:\n\n"
            "- MOQ and tier pricing for {quantities} pcs\n"
            "- CIF {port} quotation\n"
            "- {docs}\n"
            "- Production and delivery time\n\n"
            "Please send your terms including payment conditions.\n\n"
            "Best regards,\n{contact}"
        ),
    },
    "ja": {
        "subject": "お問い合わせ：{product} – MOQ、CIF {port}、適合性書類について",
        "body": (
            "ご担当者様\n\n"
            "{country}で{category}を扱う{company}の{contact}です。\n"
            "{product}の取り扱いを検討しており、以下についてご連絡をお願いいたします。\n\n"
            "- {quantities}個のMOQおよび段階価格\n"
            "- CIF {port}の見積\n"
            "- {docs}\n"
            "- 生産・納期\n\n"
            "お支払い条件を含む条件をご提示ください。\n\n"
            "よろしくお願いいたします。\n{contact}"
        ),
    },
    "ar": {
        "subject": "استفسار: {product} – الحد الأدنى للطلب وسعر CIF {port} ومستندات المطابقة",
        "body": (
            "مرحبًا،\n\n"
            "نحن {company}، متجر متخصص في {category} في {country}. "
            "ندرس إضافة {product} إلى تشكيلتنا ونأمل الحصول على:\n\n"
            "- الحد الأدنى للطلب والأسعار حسب الكمية لـ {quantities} قطعة\n"
            "- عرض CIF {port}\n"
            "- {docs}\n"
            "- مدة الإنتاج والتسليم\n\n"
            "يرجى إرسال الشروط بما في ذلك شروط الدفع.\n\n"
            "مع التحية،\n{contact}"
        ),
    },
    "fr": {
        "subject": "Demande : {product} – MOQ, CIF {port} et documents de conformité",
        "body": (
            "Bonjour,\n\n"
            "Nous sommes {company}, un distributeur de {category} en {country}. "
            "Nous étudions l'ajout de {product} à notre gamme et souhaitons obtenir :\n\n"
            "- le MOQ et les prix dégressifs pour {quantities} pièces\n"
            "- une offre CIF {port}\n"
            "- {docs}\n"
            "- le délai de production et de livraison\n\n"
            "Merci de nous transmettre vos conditions, y compris les modalités de paiement.\n\n"
            "Cordialement,\n{contact}"
        ),
    },
}

REPLY_EMAIL_COPY: dict[str, dict[str, str]] = {
    "de": {
        "subject": "Ihr Angebot: {product} – Staffelpreise {incoterm} {port}",
        "body": (
            "{salutation}\n\n"
            "vielen Dank für Ihre Anfrage zu {product}. Wir haben Ihre Anfrage geprüft und unser Angebot vorbereitet.\n\n"
            "Unser Angebot für {incoterm} {port} (gültig {validity}):\n{quantity_lines}\n\n"
            "{docs_line}\n"
            "Zahlung: {payment_terms}\n"
            "Lieferzeit: {lead_time}\n"
            "Gültigkeit: {validity}\n\n"
            "{next_step}\n\n"
            "Mit freundlichen Grüßen\n{signature}"
        ),
        "next_step": "Bitte bestätigen Sie Zielmenge, Bestimmungshafen und benötigte Unterlagen per Antwort auf diese E-Mail. Für ein 15-minütiges Gespräch nennen Sie uns gern einen passenden Termin; PI und Musterplan senden wir nach Bestätigung innerhalb eines Werktags.",
    },
    "en": {
        "subject": "Quotation: {product} – tier pricing {incoterm} {port}",
        "body": (
            "{salutation}\n\n"
            "Thank you for your inquiry about {product}. We have reviewed your requirements and prepared this offer.\n\n"
            "Our offer for {incoterm} {port} (valid for {validity}):\n{quantity_lines}\n\n"
            "{docs_line}\n"
            "Payment: {payment_terms}\n"
            "Lead time: {lead_time}\n"
            "Validity: {validity}\n\n"
            "{next_step}\n\n"
            "Best regards,\n{signature}"
        ),
        "next_step": "Please reply with your confirmation of quantity, destination port and required documents. If a 15-minute call is easier, suggest a time that works for you; after confirmation we will send the PI and sample schedule within one business day.",
    },
    "ja": {
        "subject": "お見積り：{product} – {incoterm} {port}の段階価格",
        "body": (
            "{salutation}\n\n"
            "{product}へのお問い合わせありがとうございます。ご要望を確認し、お見積りをご用意しました。\n\n"
            "{incoterm} {port}のお見積り（有効期限：{validity}）：\n{quantity_lines}\n\n"
            "{docs_line}\n"
            "お支払い：{payment_terms}\n"
            "納期：{lead_time}\n"
            "有効期限：{validity}\n\n"
            "{next_step}\n\n"
            "よろしくお願いいたします。\n{signature}"
        ),
        "next_step": "数量・仕向港・必要書類をご返信でご確認ください。15分ほどのオンライン面談が便利であれば、ご都合の良い時間をお知らせください。ご確認後、1営業日以内にPIとサンプル手配をお送りします。",
    },
    "ar": {
        "subject": "عرض سعر: {product} – أسعار حسب الكمية {incoterm} {port}",
        "body": (
            "{salutation}\n\n"
            "شكرًا لاستفساركم عن {product}. راجعنا متطلباتكم وأعددنا لكم هذا العرض.\n\n"
            "عرضنا لـ {incoterm} {port} (صالح حتى {validity}):\n{quantity_lines}\n\n"
            "{docs_line}\n"
            "الدفع: {payment_terms}\n"
            "مدة التسليم: {lead_time}\n"
            "الصلاحية: {validity}\n\n"
            "{next_step}\n\n"
            "مع التحية،\n{signature}"
        ),
        "next_step": "يرجى تأكيد الكمية وميناء الوصول والمستندات المطلوبة بالرد على هذه الرسالة. إذا كان اتصال قصير لمدة 15 دقيقة أسهل، اقترح وقتًا مناسبًا؛ سنرسل الفاتورة المبدئية وجدول العينات خلال يوم عمل بعد التأكيد.",
    },
    "fr": {
        "subject": "Offre : {product} – prix dégressifs {incoterm} {port}",
        "body": (
            "{salutation}\n\n"
            "Merci pour votre demande concernant {product}. Nous avons examiné vos besoins et préparé cette offre.\n\n"
            "Notre offre {incoterm} {port} (valable {validity}) :\n{quantity_lines}\n\n"
            "{docs_line}\n"
            "Paiement : {payment_terms}\n"
            "Délai : {lead_time}\n"
            "Validité : {validity}\n\n"
            "{next_step}\n\n"
            "Cordialement,\n{signature}"
        ),
        "next_step": "Merci de confirmer la quantité, le port de destination et les documents requis en répondant à cet e-mail. Pour un échange de 15 minutes, proposez-nous un créneau ; nous enverrons la facture proforma et le planning d'échantillons sous un jour ouvré après confirmation.",
    },
}


def build_buyer_inquiry(
    *,
    language: str,
    country: str,
    category_label: str,
    product_name: str,
    quantities_label: str,
    port: str,
    docs: str,
    company: str | None = None,
    contact: str | None = None,
) -> str:
    default_company, default_contact = DEFAULT_BUYER_COMPANIES.get(language, DEFAULT_BUYER_COMPANIES["en"])
    template = BUYER_INQUIRY_TEMPLATES.get(language, BUYER_INQUIRY_TEMPLATES["en"])
    country_localized = COUNTRY_NAMES_LOCALIZED.get(language, {}).get(country, country)
    values = {
        "product": product_name,
        "company": company or default_company,
        "contact": contact or default_contact,
        "country": country_localized,
        "category": category_label,
        "quantities": quantities_label,
        "port": port,
        "docs": docs,
    }
    return f"{template['subject']}\n\n{template['body']}".format_map(values)


def build_reply_email(
    *,
    language: str,
    product_name: str,
    quantity_lines: str,
    docs_line: str,
    port: str,
    incoterm: str,
    contact_name: str = "",
    company_name: str = "",
) -> str:
    template = REPLY_EMAIL_COPY.get(language, REPLY_EMAIL_COPY["en"])
    terms = COMMERCIAL_TERMS.get(language, COMMERCIAL_TERMS["en"])
    contact = str(contact_name or "").strip()
    company = str(company_name or "").strip()
    if contact and company:
        salutation_name = f"{contact} ({company})"
    else:
        salutation_name = contact or company
    if salutation_name:
        salutation = {
            "de": f"Guten Tag {salutation_name},",
            "en": f"Hello {salutation_name},",
            "ja": f"{salutation_name} 様",
            "ar": f"مرحبًا {salutation_name}،",
            "fr": f"Bonjour {salutation_name},",
        }.get(language, f"Hello {salutation_name},")
    else:
        salutation = {
            "de": "Guten Tag,",
            "en": "Hello,",
            "ja": "ご担当者様",
            "ar": "مرحبًا،",
            "fr": "Bonjour,",
        }.get(language, "Hello,")
    values = {
        "product": product_name,
        "quantity_lines": quantity_lines,
        "docs_line": docs_line,
        "port": port,
        "incoterm": incoterm,
        "lead_time": terms["lead_time"],
        "payment_terms": terms["payment_terms"],
        "validity": terms["validity"],
        "signature": terms["signature"],
        "salutation": salutation,
        "next_step": template.get("next_step", REPLY_EMAIL_COPY["en"].get("next_step", "")),
    }
    return f"{template['subject']}\n\n{template['body']}".format_map(values)


# ---------------------------------------------------------------------------
# 合规披露项的本地化标签（用于 v2 页面与营销包）
# ---------------------------------------------------------------------------

DISCLOSURE_LABELS: dict[str, dict[str, str]] = {
    "EU_GPSR_REP_DISCLOSURE": {
        "de": "EU-Bevollmächtigter",
        "en": "EU Responsible Person",
        "ja": "EU 代理人",
        "ar": "الممثل في الاتحاد الأوروبي",
        "fr": "Représentant UE",
    },
    "EU_EPR_PACKAGING_DISCLOSURE": {
        "de": "Verpackungsregister LUCID",
        "en": "LUCID packaging register",
        "ja": "LUCID 包装登録",
        "ar": "سجل التغليف LUCID",
        "fr": "Registre d'emballage LUCID",
    },
    "EU_WEEE_DISCLOSURE": {
        "de": "WEEE-Reg.-Nr.",
        "en": "WEEE registration no.",
        "ja": "WEEE 登録番号",
        "ar": "رقم تسجيل WEEE",
        "fr": "N° WEEE",
    },
    "DE_IMPRESSUM_DISCLOSURE": {
        "de": "Impressum",
        "en": "Imprint",
        "ja": "インプレスム",
        "ar": "بيانات الناشر",
        "fr": "Mentions légales",
    },
    "AE_G_MARK_DISCLOSURE": {
        "de": "G-Mark / ECAS",
        "en": "G-Mark / ECAS",
        "ja": "G-Mark / ECAS",
        "ar": "G-Mark / ECAS",
        "fr": "G-Mark / ECAS",
    },
    "US_FCC_DISCLOSURE": {
        "de": "FCC Part 15 compliance statement",
        "en": "FCC Part 15 compliance statement",
        "ja": "FCC Part 15 compliance statement",
        "ar": "FCC Part 15 compliance statement",
        "fr": "FCC Part 15 compliance statement",
    },
    "US_PET_CONTACT_DISCLOSURE": {
        "de": "Pet-contact material safety",
        "en": "Pet-contact material safety",
        "ja": "Pet-contact material safety",
        "ar": "Pet-contact material safety",
        "fr": "Pet-contact material safety",
    },
    "US_PROP65_DISCLOSURE": {
        "de": "California Proposition 65 notice",
        "en": "California Proposition 65 notice",
        "ja": "California Proposition 65 notice",
        "ar": "California Proposition 65 notice",
        "fr": "California Proposition 65 notice",
    },
}

DISCLOSURE_PLACEHOLDERS: dict[str, dict[str, str]] = {
    "EU_GPSR_REP_DISCLOSURE": {
        "de": "[Name, Anschrift, E-Mail]",
        "en": "[name, address, email]",
        "ja": "[氏名・所在地・メールアドレス]",
        "ar": "[الاسم، العنوان، البريد الإلكتروني]",
        "fr": "[nom, adresse, e-mail]",
    },
    "EU_EPR_PACKAGING_DISCLOSURE": {
        "de": "DE[Registrierungsnummer]",
        "en": "DE[registration number]",
        "ja": "DE[登録番号]",
        "ar": "DE[رقم التسجيل]",
        "fr": "DE[numéro d'enregistrement]",
    },
    "EU_WEEE_DISCLOSURE": {
        "de": "DE[Registrierungsnummer]",
        "en": "DE[registration number]",
        "ja": "DE[登録番号]",
        "ar": "DE[رقم التسجيل]",
        "fr": "DE[numéro d'enregistrement]",
    },
    "DE_IMPRESSUM_DISCLOSURE": {
        "de": "[Firmenname, Anschrift, E-Mail, Telefon]",
        "en": "[company name, address, email, phone]",
        "ja": "[会社名・所在地・メールアドレス・電話番号]",
        "ar": "[اسم الشركة، العنوان، البريد الإلكتروني، الهاتف]",
        "fr": "[nom de société, adresse, e-mail, téléphone]",
    },
    "AE_G_MARK_DISCLOSURE": {
        "de": "[G-Mark / ECAS / TDRA-Nummer]",
        "en": "[G-Mark / ECAS / TDRA number]",
        "ja": "[G-Mark / ECAS / TDRA 番号]",
        "ar": "[رقم G-Mark / ECAS / TDRA]",
        "fr": "[numéro G-Mark / ECAS / TDRA]",
    },
    "US_FCC_DISCLOSURE": {
        "de": "[FCC ID and responsible party to be inserted before launch]",
        "en": "[FCC ID and responsible party to be inserted before launch]",
        "ja": "[FCC ID and responsible party to be inserted before launch]",
        "ar": "[FCC ID and responsible party to be inserted before launch]",
        "fr": "[FCC ID and responsible party to be inserted before launch]",
    },
    "US_PET_CONTACT_DISCLOSURE": {
        "de": "[304 stainless steel bowl and BPA-free hopper; material and migration test report to be inserted before launch]",
        "en": "[304 stainless steel bowl and BPA-free hopper; material and migration test report to be inserted before launch]",
        "ja": "[304 stainless steel bowl and BPA-free hopper; material and migration test report to be inserted before launch]",
        "ar": "[304 stainless steel bowl and BPA-free hopper; material and migration test report to be inserted before launch]",
        "fr": "[304 stainless steel bowl and BPA-free hopper; material and migration test report to be inserted before launch]",
    },
    "US_PROP65_DISCLOSURE": {
        "de": "[warning or exposure assessment to be inserted based on supplier data]",
        "en": "[warning or exposure assessment to be inserted based on supplier data]",
        "ja": "[warning or exposure assessment to be inserted based on supplier data]",
        "ar": "[warning or exposure assessment to be inserted based on supplier data]",
        "fr": "[warning or exposure assessment to be inserted based on supplier data]",
    },
}


def localize_disclosure(disclosure: dict[str, Any], language: str) -> str:
    code = str(disclosure.get("code") or "")
    lang = language if language in LANGUAGE_META else "en"
    label = DISCLOSURE_LABELS.get(code, {}).get(lang)
    placeholder = DISCLOSURE_PLACEHOLDERS.get(code, {}).get(lang)
    if label:
        if code == "DE_IMPRESSUM_DISCLOSURE":
            return f"{label}: {placeholder or '[Angaben vor Veröffentlichung ergänzen]'}"
        return f"{label}: {placeholder or ''}".strip()
    fallback_label = str(disclosure.get("label") or code)
    return f"{fallback_label}: {disclosure.get('suggested_text') or ''}".strip()


# ---------------------------------------------------------------------------
# 各国港口与合规文件提示
# ---------------------------------------------------------------------------

PORT_BY_COUNTRY: dict[str, str] = {
    "美国": "Los Angeles",
    "德国": "Hamburg",
    "法国": "Le Havre",
    "英国": "Felixstowe",
    "日本": "Yokohama",
    "澳大利亚": "Sydney",
    "加拿大": "Vancouver",
    "新加坡": "Singapore",
    "阿联酋": "Jebel Ali",
}

DOCS_BY_LANGUAGE_COUNTRY: dict[str, dict[str, str]] = {
    "德国": {
        "de": "CE-Konformitätserklärung, WEEE-Registrierung und Verpackungsregister-Nachweis (LUCID)",
        "en": "CE declaration of conformity, WEEE registration and LUCID packaging register evidence",
    },
    "法国": {
        "fr": "déclaration CE, enregistrement WEEE et justificatif du registre d'emballage (LUCID/Triman)",
        "en": "CE declaration, WEEE registration and LUCID/Triman packaging register evidence",
    },
    "美国": {
        "en": "FCC test report and FCC ID (if applicable), pet-contact material/BPA and migration test reports, California Prop 65 assessment, and UL/ETL safety documentation where required",
    },
    "日本": {
        "ja": "PSE・技術適合証明など、該当する安全・無線書類",
        "en": "PSE/technical conformity documentation (where applicable)",
    },
    "阿联酋": {
        "ar": "مستندات G-Mark / ECAS وموافقة TDRA للاجهزة اللاسلكية إن وجدت",
        "en": "G-Mark / ECAS documentation and TDRA approval if wireless",
    },
    "英国": {
        "en": "UKCA/CE conformity documentation and UK WEEE registration evidence",
    },
    "澳大利亚": {
        "en": "RCM/EMC documentation and applicable mandatory safety test reports",
    },
    "加拿大": {
        "en": "ISED radio certification and applicable provincial electrical safety documentation",
    },
    "新加坡": {
        "en": "IMDA equipment registration and applicable controlled-goods safety documentation",
    },
}


def compliance_docs_hint(language: str, country: str) -> str:
    options = DOCS_BY_LANGUAGE_COUNTRY.get(country, {})
    return options.get(language) or options.get("en") or "relevant product and conformity documents"


def format_local_quantity(value: int | float, language: str) -> str:
    return _localized_number(value, language, 0)


PER_UNIT_LABELS: dict[str, str] = {
    "de": "pro Stück",
    "en": "per unit",
    "ja": "1個あたり",
    "ar": "للقطعة",
    "fr": "l'unité",
}


def compliance_docs_line(language: str, country: str) -> str:
    docs = compliance_docs_hint(language, country)
    templates = {
        "de": "{docs} werden mit den Versanddokumenten bereitgestellt.",
        "en": "{docs} will be provided with the shipping documents.",
        "ja": "{docs}を出荷書類と合わせてご提供します。",
        "ar": "سيتم توفير {docs} مع مستندات الشحن.",
        "fr": "{docs} seront fournis avec les documents d'expédition.",
    }
    template = templates.get(language, templates["en"])
    return template.format(docs=docs)
