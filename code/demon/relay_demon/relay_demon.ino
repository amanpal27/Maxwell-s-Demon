/*
  relay_demon.ino  -  Electrical Maxwell's demon: relay controller (Arduino Uno)

  Wiring (lab manual section 4):
    D2  <- LM311 pin 7 (COL OUT), with the 10k pull-up to +5V on the breadboard
    D7  -> relay module IN
    A0  <- Cs divider midpoint (R1 = R2 = 10k, so true Cs voltage = 2 x reading)
    A5     leave UNCONNECTED (its floating reading seeds the random timer)

  Every cycle (manual section 3.2 / 5.5):
    1. WAIT    a random time, uniform in [GAP_MIN_MS, GAP_MAX_MS]  (not a fixed 3 s)
    2. SENSE   sample the comparator n = tau / dt times over the window tau
    3. DECIDE  m = 1 (+) if most samples were HIGH, else 0 (-)   (tie -> last sample)
    4. SWITCH  read V_before, close the relay for SWITCH_MS
                 DEMON mode: only if m = 1      BLIND mode: every cycle (control run)
               open it, wait RELEASE_MS, read V_after
    5. REPORT  one DATA line; work per cycle w = 0.5 * Cs * (V_after^2 - V_before^2)
  A cycle where the relay did not fire still waits the same SWITCH_MS and reads
  V_before/V_after, so those rows give the no-switch drift baseline.

  Serial: 115200 baud, newline-terminated commands
    P3 / P5 / P7   start that phase (first run)
    NEXT           start the next run of the phase (after RUN_COMPLETE)
    STOP           abort, relay off
    DEMON / BLIND  feedback on / off (only between runs)
    TAU <ms>       window tau used in Phase 3 and 7 (Phase 5 sweeps its own six values)
    STATUS         print the current state
    HEADER         reprint the column names
*/

#include <Arduino.h>

// ---------------- pins ----------------
const byte COMP_PIN  = 2;
const byte RELAY_PIN = 7;
const byte CAP_PIN   = A0;
const byte SEED_PIN  = A5;

// Most relay modules switch ON with IN = HIGH (as the manual assumes). If yours
// clicks ON at power-up and OFF during pulses, it is active-LOW: swap these two.
const byte RELAY_ON  = HIGH;
const byte RELAY_OFF = LOW;

// ---------------- timing ----------------
const unsigned long GAP_MIN_MS = 1500;  // random wait before each cycle ...
const unsigned long GAP_MAX_MS = 4500;  // ... uniform between these (mean 3 s)
const unsigned int  SWITCH_MS  = 20;    // relay IN held ON for this long
const unsigned int  RELEASE_MS = 5;     // relay contacts need ~5 ms to open
const unsigned long SAMPLE_US  = 1000;  // dt: comparator sampling interval inside tau
const byte          ADC_AVG    = 4;     // ADC readings averaged for each voltage

// ---------------- conversion ----------------
const float ADC_REF = 5.00;  // measure the Arduino 5V pin with a DMM and put it here
const float DIVIDER = 2.0;   // (R1 + R2) / R2

// ---------------- phases ----------------
enum Phase : byte { IDLE, PHASE_3, PHASE_5, PHASE_7 };
enum Mode  : byte { DEMON, BLIND };

const char* const  P3_RUNS[]   = {"C1uF", "C10uF", "C100uF"};
const char* const  P5_RUNS[]   = {"TAU1", "TAU2", "TAU3", "TAU4", "TAU5", "TAU6"};
const unsigned int P5_TAU_MS[] = {1, 2, 5, 10, 20, 50};
const char* const  P7_RUNS[]   = {"T0", "T27", "T50"};

const unsigned int P3_CYCLES = 40;
const unsigned int P5_CYCLES = 500;  // manual: >= 500 cycles per tau
const unsigned int P7_CYCLES = 500;  // manual: >= 500 cycles per temperature

// ---------------- state ----------------
Phase phase = IDLE;
Mode  mode  = DEMON;
unsigned int fixedTauMs = 10;  // tau for Phase 3 and 7 (set with TAU <ms>)

byte runIndex = 0;
unsigned int cycle = 0;
bool running = false;
bool awaitingNext = false;

unsigned long lastCycleEnd = 0;
unsigned long gapMs = 0;

char cmdBuf[24];
byte cmdLen = 0;

// ---------------- helpers ----------------
const char* phaseName() {
  switch (phase) {
    case PHASE_3: return "PHASE3";
    case PHASE_5: return "PHASE5";
    case PHASE_7: return "PHASE7";
    default:      return "IDLE";
  }
}

byte runCount() {
  switch (phase) {
    case PHASE_3: return sizeof(P3_RUNS) / sizeof(P3_RUNS[0]);
    case PHASE_5: return sizeof(P5_RUNS) / sizeof(P5_RUNS[0]);
    case PHASE_7: return sizeof(P7_RUNS) / sizeof(P7_RUNS[0]);
    default:      return 0;
  }
}

const char* runNameAt(byte i) {
  switch (phase) {
    case PHASE_3: return P3_RUNS[i];
    case PHASE_5: return P5_RUNS[i];
    case PHASE_7: return P7_RUNS[i];
    default:      return "NONE";
  }
}

const char* runName() { return runNameAt(runIndex); }

unsigned int cycleLimit() {
  switch (phase) {
    case PHASE_3: return P3_CYCLES;
    case PHASE_5: return P5_CYCLES;
    case PHASE_7: return P7_CYCLES;
    default:      return 0;
  }
}

unsigned int tauMs() {
  return (phase == PHASE_5) ? P5_TAU_MS[runIndex] : fixedTauMs;
}

const char* modeName() { return (mode == DEMON) ? "DEMON" : "BLIND"; }

unsigned long newGap() { return random(GAP_MIN_MS, GAP_MAX_MS + 1); }

float readCapVolts() {
  unsigned int sum = 0;
  for (byte i = 0; i < ADC_AVG; i++) sum += analogRead(CAP_PIN);
  return (sum / (float)ADC_AVG) * ADC_REF / 1023.0 * DIVIDER;
}

void seedRandom() {
  unsigned long seed = 0;
  for (byte i = 0; i < 32; i++) {
    seed = (seed << 1) ^ (unsigned long)analogRead(SEED_PIN) ^ micros();
    delay(1);
  }
  randomSeed(seed);
}

// ---------------- messages ----------------
void printHeader() {
  Serial.println(F("HEADER,phase,run,mode,tau_ms,cycle,t_switch_ms,gap_ms,"
                   "n_samples,n_high,m,fired,flips,v_before_V,v_after_V"));
}

void printConfig() {
  Serial.print(F("CONFIG,gap_ms="));  Serial.print(GAP_MIN_MS);
  Serial.print('-');                  Serial.print(GAP_MAX_MS);
  Serial.print(F(",switch_ms="));     Serial.print(SWITCH_MS);
  Serial.print(F(",release_ms="));    Serial.print(RELEASE_MS);
  Serial.print(F(",sample_us="));     Serial.print(SAMPLE_US);
  Serial.print(F(",adc_avg="));       Serial.print(ADC_AVG);
  Serial.print(F(",adc_ref="));       Serial.print(ADC_REF, 3);
  Serial.print(F(",divider="));       Serial.print(DIVIDER, 3);
  Serial.print(F(",relay_on="));      Serial.println(RELAY_ON == HIGH ? F("HIGH") : F("LOW"));
}

void printStatus() {
  Serial.print(F("STATUS,"));   Serial.print(phaseName());
  Serial.print(',');            Serial.print(phase == IDLE ? "NONE" : runName());
  Serial.print(',');            Serial.print(modeName());
  Serial.print(F(",tau_ms="));  Serial.print(phase == IDLE ? fixedTauMs : tauMs());
  Serial.print(F(",cycle="));   Serial.print(cycle);
  Serial.print('/');            Serial.print(cycleLimit());
  Serial.print(',');
  Serial.println(running ? F("RUNNING") : (awaitingNext ? F("WAITING_FOR_NEXT") : F("IDLE")));
}

// ---------------- run control ----------------
void beginRun(const __FlashStringHelper* tag) {
  cycle = 0;
  running = true;
  awaitingNext = false;
  lastCycleEnd = millis();
  gapMs = newGap();

  Serial.print(tag);           Serial.print(',');
  Serial.print(phaseName());   Serial.print(',');
  Serial.print(runName());     Serial.print(',');
  Serial.print(modeName());
  Serial.print(F(",tau_ms=")); Serial.print(tauMs());
  Serial.print(F(",cycles=")); Serial.println(cycleLimit());
}

void endRun() {
  running = false;
  Serial.print(F("RUN_COMPLETE,")); Serial.print(phaseName());
  Serial.print(',');                Serial.println(runName());

  if (runIndex + 1 >= runCount()) {
    Serial.print(F("PHASE_COMPLETE,")); Serial.println(phaseName());
    phase = IDLE;
    awaitingNext = false;
  } else {
    awaitingNext = true;
    Serial.print(F("NEXT_UP,")); Serial.println(runNameAt(runIndex + 1));
    Serial.println(F("Change the setup for that run, then send NEXT"));
  }
}

void startPhase(Phase p) {
  if (running || awaitingNext) {
    Serial.println(F("BUSY,send STOP first"));
    return;
  }
  phase = p;
  runIndex = 0;
  beginRun(F("START"));
}

void nextRun() {
  if (!awaitingNext) {
    Serial.println(F("NO_RUN_WAITING"));
    return;
  }
  runIndex++;
  beginRun(F("NEXT_RUN"));
}

void stopAll() {
  digitalWrite(RELAY_PIN, RELAY_OFF);
  running = false;
  awaitingNext = false;
  phase = IDLE;
  Serial.println(F("STOPPED"));
}

// ---------------- one demon cycle ----------------
void runCycle() {
  const unsigned int tau = tauMs();
  unsigned int n = (unsigned long)tau * 1000UL / SAMPLE_US;
  if (n == 0) n = 1;

  // 1. SENSE: n comparator samples, dt apart
  unsigned int nHigh = 0;
  unsigned int flips = 0;
  byte prev = digitalRead(COMP_PIN);
  byte s = prev;
  const unsigned long t0 = micros();
  for (unsigned int i = 0; i < n; i++) {
    while (micros() - t0 < (unsigned long)i * SAMPLE_US) { }
    s = digitalRead(COMP_PIN);
    nHigh += s;
    if (s != prev) { flips++; prev = s; }
  }

  // 2. DECIDE: sign of the window average (majority vote, tie -> last sample)
  byte m;
  if (2 * nHigh > n)      m = 1;
  else if (2 * nHigh < n) m = 0;
  else                    m = s;
  const bool fire = (mode == BLIND) || (m == 1);

  // 3. SWITCH: identical timing whether or not the relay closes
  const float vBefore = readCapVolts();
  const unsigned long tSwitch = millis();
  if (fire) digitalWrite(RELAY_PIN, RELAY_ON);
  delay(SWITCH_MS);
  digitalWrite(RELAY_PIN, RELAY_OFF);
  delay(RELEASE_MS);
  const float vAfter = readCapVolts();

  cycle++;

  // 4. REPORT
  Serial.print(F("DATA,"));
  Serial.print(phaseName());    Serial.print(',');
  Serial.print(runName());      Serial.print(',');
  Serial.print(modeName());     Serial.print(',');
  Serial.print(tau);            Serial.print(',');
  Serial.print(cycle);          Serial.print(',');
  Serial.print(tSwitch);        Serial.print(',');
  Serial.print(gapMs);          Serial.print(',');
  Serial.print(n);              Serial.print(',');
  Serial.print(nHigh);          Serial.print(',');
  Serial.print(m);              Serial.print(',');
  Serial.print(fire ? 1 : 0);   Serial.print(',');
  Serial.print(flips);          Serial.print(',');
  Serial.print(vBefore, 3);     Serial.print(',');
  Serial.println(vAfter, 3);

  // 5. schedule the next cycle at a new random time
  lastCycleEnd = millis();
  gapMs = newGap();

  if (cycle >= cycleLimit()) endRun();
}

// ---------------- commands ----------------
void handleCommand(char* cmd) {
  if (!strcmp(cmd, "P3"))          startPhase(PHASE_3);
  else if (!strcmp(cmd, "P5"))     startPhase(PHASE_5);
  else if (!strcmp(cmd, "P7"))     startPhase(PHASE_7);
  else if (!strcmp(cmd, "NEXT"))   nextRun();
  else if (!strcmp(cmd, "STOP"))   stopAll();
  else if (!strcmp(cmd, "STATUS")) printStatus();
  else if (!strcmp(cmd, "HEADER")) printHeader();
  else if (!strcmp(cmd, "DEMON") || !strcmp(cmd, "BLIND")) {
    if (running) { Serial.println(F("BUSY,change mode between runs")); return; }
    mode = (cmd[0] == 'D') ? DEMON : BLIND;
    Serial.print(F("MODE,")); Serial.println(modeName());
  }
  else if (!strncmp(cmd, "TAU", 3)) {
    if (running) { Serial.println(F("BUSY,change tau between runs")); return; }
    const char* p = cmd + 3;
    while (*p == ' ' || *p == '=') p++;
    long v = atol(p);
    if (v < 1 || v > 1000) { Serial.println(F("INVALID_TAU,use 1-1000 ms")); return; }
    fixedTauMs = (unsigned int)v;
    Serial.print(F("TAU_SET,")); Serial.println(fixedTauMs);
  }
  else {
    Serial.print(F("INVALID_COMMAND,")); Serial.println(cmd);
  }
}

void readCommands() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      if (cmdLen > 0) {            // blank lines are ignored
        cmdBuf[cmdLen] = '\0';
        handleCommand(cmdBuf);
        cmdLen = 0;
      }
    } else if (cmdLen < sizeof(cmdBuf) - 1) {
      cmdBuf[cmdLen++] = toupper(c);
    }
  }
}

// ---------------- main ----------------
void setup() {
  pinMode(RELAY_PIN, OUTPUT);
  digitalWrite(RELAY_PIN, RELAY_OFF);
  pinMode(COMP_PIN, INPUT);  // external 10k pull-up per manual; use INPUT_PULLUP if it is missing

  Serial.begin(115200);
  seedRandom();

  Serial.println(F("READY,relay_demon v2"));
  Serial.println(F("COMMANDS: P3 P5 P7 NEXT STOP DEMON BLIND TAU<ms> STATUS HEADER"));
  printConfig();
  printHeader();
}

void loop() {
  readCommands();
  if (running && millis() - lastCycleEnd >= gapMs) runCycle();
}
