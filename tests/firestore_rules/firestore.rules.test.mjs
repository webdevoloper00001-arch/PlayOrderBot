import test, { after, before, describe } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import {
  assertFails,
  assertSucceeds,
  initializeTestEnvironment,
} from "@firebase/rules-unit-testing";
import {
  collection,
  deleteDoc,
  doc,
  getDoc,
  getDocs,
  query,
  setDoc,
  updateDoc,
  where,
} from "firebase/firestore";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const RULES_PATH = path.resolve(__dirname, "..", "..", "firestore.rules");
const PROJECT_ID = "playorderbot-a371b";
const EMULATOR_HOST = "127.0.0.1";
const EMULATOR_PORT = 8080;

// Safety guard: refuse to initialize against any non-localhost endpoint
if (
  process.env.FIRESTORE_EMULATOR_HOST &&
  !process.env.FIRESTORE_EMULATOR_HOST.startsWith("127.0.0.1:") &&
  !process.env.FIRESTORE_EMULATOR_HOST.startsWith("localhost:")
) {
  throw new Error(
    `SAFETY STOP: FIRESTORE_EMULATOR_HOST must target localhost, got ${process.env.FIRESTORE_EMULATOR_HOST}`
  );
}

let testEnv;

async function seedFixtures() {
  await testEnv.withSecurityRulesDisabled(async (ctx) => {
    const db = ctx.firestore();
    const nowStr = "2026-11-12 12:00:00";

    // Users (integer id/telegram_id matching backend firestore_repo.py)
    await setDoc(doc(db, "users", "1001"), {
      id: 1001,
      telegram_id: 1001,
      username: "seller_one",
      first_name: "Seller One",
      language: "en",
      account_status: "ACTIVE",
      created_at: nowStr,
      updated_at: nowStr,
    });
    await setDoc(doc(db, "users", "1002"), {
      id: 1002,
      telegram_id: 1002,
      username: "seller_two",
      first_name: "Seller Two",
      language: "bn",
      account_status: "ACTIVE",
      created_at: nowStr,
      updated_at: nowStr,
    });

    // Balances
    await setDoc(doc(db, "balances", "1001"), {
      user_id: 1001,
      telegram_id: 1001,
      available_paisa: 50000,
      reserved_paisa: 0,
      lifetime_credited_paisa: 50000,
      lifetime_paid_paisa: 0,
      available_gpc: 2,
      available_coupon: 0,
      updated_at: nowStr,
    });
    await setDoc(doc(db, "balances", "1002"), {
      user_id: 1002,
      telegram_id: 1002,
      available_paisa: 90000,
      reserved_paisa: 30000,
      lifetime_credited_paisa: 120000,
      lifetime_paid_paisa: 0,
      available_gpc: 1,
      available_coupon: 1,
      updated_at: nowStr,
    });

    // Orders (integer user_id and malformed missing-owner doc)
    await setDoc(doc(db, "orders", "ORD-1001"), {
      order_code: "ORD-1001",
      user_id: 1001,
      telegram_id: 1001,
      order_id_normalized: "GPA.1111-2222-3333-10001",
      item_type: "GPC",
      submission_status: "APPROVED",
      verification_status: "GOOGLE_API_CONFIRMED",
      financial_status: "CREDITED",
      reward_amount_minor: 8500,
      is_expired: false,
      created_at: nowStr,
      updated_at: nowStr,
    });
    await setDoc(doc(db, "orders", "ORD-1002"), {
      order_code: "ORD-1002",
      user_id: 1002,
      telegram_id: 1002,
      order_id_normalized: "GPA.1111-2222-3333-10002",
      item_type: "Coupon",
      submission_status: "APPROVED",
      verification_status: "GOOGLE_API_CONFIRMED",
      financial_status: "CREDITED",
      reward_amount_minor: 7500,
      is_expired: false,
      created_at: nowStr,
      updated_at: nowStr,
    });
    await setDoc(doc(db, "orders", "ORD-NO-OWNER"), {
      order_code: "ORD-NO-OWNER",
      submission_status: "PENDING_REVIEW",
      created_at: nowStr,
    });

    // Ledger Transactions
    await setDoc(doc(db, "ledger_transactions", "TX-1001"), {
      entry_code: "TX-1001",
      user_id: 1001,
      telegram_id: 1001,
      entry_type: "ORDER_CREDIT",
      amount_minor: 8500,
      currency: "BDT",
      related_order_id: "ORD-1001",
      created_by: "SYSTEM",
      created_at: nowStr,
    });
    await setDoc(doc(db, "ledger_transactions", "TX-1002"), {
      entry_code: "TX-1002",
      user_id: 1002,
      telegram_id: 1002,
      entry_type: "ORDER_CREDIT",
      amount_minor: 7500,
      currency: "BDT",
      related_order_id: "ORD-1002",
      created_by: "SYSTEM",
      created_at: nowStr,
    });

    // Withdrawals
    await setDoc(doc(db, "withdrawals", "PAY-1001"), {
      payout_code: "PAY-1001",
      user_id: 1001,
      telegram_id: 1001,
      amount_minor: 30000,
      currency: "BDT",
      payment_method: "bKash",
      recipient_wallet: "01711111001",
      status: "REQUESTED",
      idempotency_key: "upd_1001",
      created_at: nowStr,
      updated_at: nowStr,
    });
    await setDoc(doc(db, "withdrawals", "PAY-1002"), {
      payout_code: "PAY-1002",
      user_id: 1002,
      telegram_id: 1002,
      amount_minor: 30000,
      currency: "BDT",
      payment_method: "Nagad",
      recipient_wallet: "01811111002",
      status: "REQUESTED",
      idempotency_key: "upd_1002",
      created_at: nowStr,
      updated_at: nowStr,
    });

    // Payment methods
    await setDoc(doc(db, "payment_methods", "1001"), {
      telegram_id: 1001,
      bkash: "01711111001",
      updated_at: nowStr,
    });
    await setDoc(doc(db, "payment_methods", "1002"), {
      telegram_id: 1002,
      nagad: "01811111002",
      updated_at: nowStr,
    });

    // Settings, Support Records, Disputes, Audit Logs, Internal Collections
    await setDoc(doc(db, "settings", "maintenance_mode"), {
      key: "maintenance_mode",
      value: "false",
      updated_at: nowStr,
    });
    await setDoc(doc(db, "support_records", "TKT-1001"), {
      record_code: "TKT-1001",
      ticket_code: "TKT-1001",
      record_type: "TICKET",
      user_id: 1001,
      message: "Need help",
      status: "OPEN",
      created_at: nowStr,
    });
    await setDoc(doc(db, "support_records", "TKT-1002"), {
      record_code: "TKT-1002",
      ticket_code: "TKT-1002",
      record_type: "TICKET",
      user_id: 1002,
      message: "Private ticket",
      status: "OPEN",
      created_at: nowStr,
    });
    await setDoc(doc(db, "disputes", "DSP-1001"), {
      dispute_code: "DSP-1001",
      order_code: "ORD-1001",
      user_id: 1001,
      reason: "Order dispute",
      status: "OPEN",
      created_at: nowStr,
    });
    await setDoc(doc(db, "disputes", "DSP-1002"), {
      dispute_code: "DSP-1002",
      order_code: "ORD-1002",
      user_id: 1002,
      reason: "Other user dispute",
      status: "OPEN",
      created_at: nowStr,
    });
    await setDoc(doc(db, "audit_logs", "AUD-0001"), {
      log_id: "AUD-0001",
      actor_telegram_id: 9999,
      action: "ORDER_APPROVE",
      entity_type: "ORDER",
      entity_id: "ORD-1001",
      created_at: nowStr,
    });
    await setDoc(doc(db, "bot_state", "user_1001"), {
      data_json: "{\"lang\":\"en\"}",
      updated_at: nowStr,
    });
    await setDoc(doc(db, "webhook_updates", "99001"), {
      update_id: 99001,
      status: "COMPLETED",
    });
  });
}

before(async () => {
  const rules = fs.readFileSync(RULES_PATH, "utf8");
  testEnv = await initializeTestEnvironment({
    projectId: PROJECT_ID,
    firestore: {
      host: EMULATOR_HOST,
      port: EMULATOR_PORT,
      rules,
    },
  });
  await testEnv.clearFirestore();
  await seedFixtures();
});

after(async () => {
  if (testEnv) {
    await testEnv.cleanup();
  }
});

describe("PlayOrderBot Firestore Security Rules Verification", () => {
  test("1. Unauthenticated clients cannot read any protected or internal collection", async () => {
    const anonDb = testEnv.unauthenticatedContext().firestore();
    const targets = [
      ["users", "1001"],
      ["balances", "1001"],
      ["orders", "ORD-1001"],
      ["ledger_transactions", "TX-1001"],
      ["withdrawals", "PAY-1001"],
      ["payment_methods", "1001"],
      ["settings", "maintenance_mode"],
      ["support_records", "TKT-1001"],
      ["disputes", "DSP-1001"],
      ["audit_logs", "AUD-0001"],
      ["bot_state", "user_1001"],
      ["webhook_updates", "99001"],
      ["arbitrary_collection", "doc1"],
    ];
    for (const [colName, docId] of targets) {
      await assertFails(getDoc(doc(anonDb, colName, docId)));
    }
  });

  test("2. Unauthenticated clients cannot create or modify protected documents", async () => {
    const anonDb = testEnv.unauthenticatedContext().firestore();
    await assertFails(setDoc(doc(anonDb, "users", "7777"), { telegram_id: 7777 }));
    await assertFails(setDoc(doc(anonDb, "balances", "1001"), { available_paisa: 999999 }));
    await assertFails(setDoc(doc(anonDb, "orders", "ORD-FAKE"), { order_code: "ORD-FAKE" }));
    await assertFails(setDoc(doc(anonDb, "ledger_transactions", "TX-FAKE"), { amount_minor: 999999 }));
    await assertFails(setDoc(doc(anonDb, "withdrawals", "PAY-FAKE"), { status: "PAID" }));
    await assertFails(setDoc(doc(anonDb, "webhook_updates", "1"), { status: "COMPLETED" }));
  });

  test("3. Authenticated normal user can read own permitted records (including int user_id docs) and settings", async () => {
    const userADb = testEnv.authenticatedContext("1001").firestore();

    await assertSucceeds(getDoc(doc(userADb, "users", "1001")));
    await assertSucceeds(getDoc(doc(userADb, "balances", "1001")));
    await assertSucceeds(getDoc(doc(userADb, "orders", "ORD-1001")));
    await assertSucceeds(getDoc(doc(userADb, "ledger_transactions", "TX-1001")));
    await assertSucceeds(getDoc(doc(userADb, "withdrawals", "PAY-1001")));
    await assertSucceeds(getDoc(doc(userADb, "payment_methods", "1001")));
    await assertSucceeds(getDoc(doc(userADb, "support_records", "TKT-1001")));
    await assertSucceeds(getDoc(doc(userADb, "disputes", "DSP-1001")));
    await assertSucceeds(getDoc(doc(userADb, "settings", "maintenance_mode")));

    // Filtered query scoped to own integer user_id succeeds
    const ownOrdersQ = query(collection(userADb, "orders"), where("user_id", "==", 1001));
    await assertSucceeds(getDocs(ownOrdersQ));
  });

  test("4. Authenticated normal user cannot read another user's private records, unowned queries, audit logs, or internal docs", async () => {
    const userADb = testEnv.authenticatedContext("1001").firestore();

    await assertFails(getDoc(doc(userADb, "users", "1002")));
    await assertFails(getDoc(doc(userADb, "balances", "1002")));
    await assertFails(getDoc(doc(userADb, "orders", "ORD-1002")));
    await assertFails(getDoc(doc(userADb, "ledger_transactions", "TX-1002")));
    await assertFails(getDoc(doc(userADb, "withdrawals", "PAY-1002")));
    await assertFails(getDoc(doc(userADb, "payment_methods", "1002")));
    await assertFails(getDoc(doc(userADb, "support_records", "TKT-1002")));
    await assertFails(getDoc(doc(userADb, "disputes", "DSP-1002")));

    // Collection-wide list without user filter must fail
    await assertFails(getDocs(collection(userADb, "orders")));
    await assertFails(getDocs(collection(userADb, "withdrawals")));

    // Malformed order lacking user_id/telegram_id is denied safely
    await assertFails(getDoc(doc(userADb, "orders", "ORD-NO-OWNER")));

    // Admin-only & backend-internal collections denied for regular users
    await assertFails(getDoc(doc(userADb, "audit_logs", "AUD-0001")));
    await assertFails(getDoc(doc(userADb, "bot_state", "user_1001")));
    await assertFails(getDoc(doc(userADb, "webhook_updates", "99001")));
  });

  test("5. Authenticated normal user cannot modify own balance, ledger, withdrawal status, suspension status, or grant admin", async () => {
    const userADb = testEnv.authenticatedContext("1001").firestore();

    await assertFails(updateDoc(doc(userADb, "balances", "1001"), { available_paisa: 9999999 }));
    await assertFails(
      setDoc(doc(userADb, "ledger_transactions", "TX-SELF-CREDIT"), {
        entry_code: "TX-SELF-CREDIT",
        user_id: 1001,
        entry_type: "ORDER_CREDIT",
        amount_minor: 50000,
        currency: "BDT",
        created_by: "1001",
      })
    );
    await assertFails(updateDoc(doc(userADb, "withdrawals", "PAY-1001"), { status: "PAID" }));
    await assertFails(updateDoc(doc(userADb, "orders", "ORD-1001"), { reward_amount_minor: 999999 }));
    await assertFails(updateDoc(doc(userADb, "users", "1001"), { account_status: "TRUSTED" }));
    await assertFails(updateDoc(doc(userADb, "users", "1001"), { account_status: "ACTIVE", admin: true, role: "admin" }));
    await assertFails(deleteDoc(doc(userADb, "users", "1001")));
    await assertFails(updateDoc(doc(userADb, "settings", "maintenance_mode"), { value: "true" }));
  });

  test("6. Admin authorization architecture: Telegram ID alone gives zero client privileges; Firebase custom claims grant read-only oversight", async () => {
    // Plain Telegram numeric ID (even an admin bot ID like "9999") without Firebase Admin custom claims has zero admin read privilege
    const plainBotAdminUidDb = testEnv.authenticatedContext("9999").firestore();
    await assertFails(getDoc(doc(plainBotAdminUidDb, "audit_logs", "AUD-0001")));
    await assertFails(getDoc(doc(plainBotAdminUidDb, "users", "1001")));
    await assertFails(getDoc(doc(plainBotAdminUidDb, "balances", "1001")));

    // Unverified synthetic email is denied
    const unverifiedEmailAdminDb = testEnv
      .authenticatedContext("spoof", { email: "admin@playorderbot.internal", email_verified: false })
      .firestore();
    await assertFails(getDoc(doc(unverifiedEmailAdminDb, "audit_logs", "AUD-0001")));

    // Authenticated Firebase custom claim { admin: true } or { role: "admin" } can read protected collections,
    // still cannot perform direct client writes (privileged mutations remain server-side Admin SDK only),
    // and still cannot access internal bot_state / webhook_updates.
    for (const claims of [{ admin: true }, { role: "admin" }]) {
      const adminDb = testEnv.authenticatedContext("fb_admin_uid", claims).firestore();
      await assertSucceeds(getDoc(doc(adminDb, "audit_logs", "AUD-0001")));
      await assertSucceeds(getDoc(doc(adminDb, "users", "1001")));
      await assertSucceeds(getDoc(doc(adminDb, "orders", "ORD-1002")));
      await assertSucceeds(getDoc(doc(adminDb, "withdrawals", "PAY-1002")));

      await assertFails(updateDoc(doc(adminDb, "balances", "1001"), { available_paisa: 100 }));
      await assertFails(updateDoc(doc(adminDb, "withdrawals", "PAY-1001"), { status: "PAID" }));
      await assertFails(getDoc(doc(adminDb, "bot_state", "user_1001")));
      await assertFails(getDoc(doc(adminDb, "webhook_updates", "99001")));
    }
  });
});

