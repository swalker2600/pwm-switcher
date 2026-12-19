// Five-channel WiFi PWM switcher
//
// Five IRLB8721PBF low-side MOSFET switches, each driven straight from a GPIO through a
// 47 ohm gate resistor with a 10k gate pull-down. Duty is set over WiFi as a float from
// 0.0 to 100.0 per channel. All outputs are off at boot and stay off until told otherwise.
//
// Builds for either board; the right pins and PWM driver are picked automatically:
//   Wemos D1 mini v4 (ESP8266)  timer-based PWM from the core's waveform generator
//   ESP32-S3                    LEDC hardware PWM
//
// Pinout (GPIO numbers):
//               D1 mini     ESP32-S3
//   CH0 gate    GPIO15      GPIO4
//   CH1 gate    GPIO16      GPIO5
//   CH2 gate    GPIO12      GPIO6
//   CH3 gate    GPIO13      GPIO7
//   CH4 gate    GPIO14      GPIO15
//   OLED SDA    GPIO4       GPIO8
//   OLED SCL    GPIO5       GPIO9
//   OLED VCC    3V3         3V3
//
// On the D1 mini the OLED is on the standard I2C pins. (It would not run on GPIO0/GPIO2.)
// GPIO0 and GPIO2 must be high at boot, so they can't drive gates. That leaves GPIO16 for
// CH1, which the boot ROM drives high for a moment at power-up and reset: CH1 can blip on
// briefly at boot, so give it a load that doesn't mind.
//
// Libraries: ESP8266 or ESP32 Arduino core, U8g2.
// Copy secrets.h.example to secrets.h and fill in your network.
//
// HTTP endpoints (GET or POST, parameters in the query string or form body):
//   /                          web page with a slider per channel
//   /api/state                 JSON, all channels
//   /api/set?ch=N&duty=F       set channel N (0-4, or "all") to F percent (0.0-100.0)
//   /api/set?d0=F&d2=F...      set several channels at once
//   /api/duty?ch=N             plain text duty of channel N in percent
//   /api/off                   all channels off
// /api/set and /api/off answer with the same JSON as /api/state.

#include "health.h"
#if defined( ESP8266 )
#include <ESP8266WebServer.h>
#include <ESP8266WiFi.h>
#include <ESP8266mDNS.h>
typedef ESP8266WebServer WebServerT;
#elif defined( ESP32 )
#include <ESPmDNS.h>
#include <WebServer.h>
#include <WiFi.h>
typedef WebServer WebServerT;
#else
#error "Build for an ESP8266 (Wemos D1 mini) or an ESP32-S3"
#endif
#include "secrets.h"
#include <U8g2lib.h>
#include <Wire.h>
#include <math.h>
#if defined( ESP8266 )
#include <core_esp8266_waveform.h> // startWaveformClockCycles, for staggered phases
#endif

// ---------------------------------------------------------------- settings

const char *HOSTNAME = "pwm-switcher"; // also http://pwm-switcher.local

// Static IP. Set USE_STATIC_IP to 0 for DHCP.
#define USE_STATIC_IP 1
IPAddress STATIC_IP( 192, 168, 8, 52 );
IPAddress STATIC_GATEWAY( 192, 168, 8, 1 );
IPAddress STATIC_SUBNET( 255, 255, 255, 0 );
IPAddress STATIC_DNS( 192, 168, 8, 1 );

const uint8_t NUM_CH = 5;
const char *CHANNEL_NAMES[NUM_CH] = { "CH0", "CH1", "CH2", "CH3", "CH4" };

// PWM frequency. 1 kHz keeps MOSFET switching loss tiny (about 20 mW at 12 V 5 A) and
// gives 0.1 % steps or better on both boards. See the README before raising it: on the
// D1 mini, resolution drops as frequency goes up; on the ESP32-S3, 20 kHz still has
// 11 bits and puts fan or coil whine above hearing.
const uint32_t PWM_FREQ_HZ = 1000;

// D1 mini only: spread the channels' PWM phases evenly over the period, so they don't all
// switch on and off at the same moment. With five loads on one supply that turns a full
// on/off pulse of the total current into a small ripple, which the supply, the wiring and
// any meter on the line handle far better. 0 keeps the core's default, where every channel
// switches on at the start of the period.
#define STAGGER_PHASES 1

// Failsafe: if no /api/set or /api/off arrives for this many seconds, every channel is
// turned off. 0 disables it. Useful when another controller drives this one: if that
// controller crashes or the network drops, the loads don't stay on.
const uint32_t FAILSAFE_TIMEOUT_S = 10; // peliter-ai-v12 resends every 2 s

// OLED: set to 0 if there's no display. OLED_ROTATION U8G2_R2 flips it upside down.
#define USE_OLED 1
#define OLED_ROTATION U8G2_R2

// ---------------------------------------------------------------- pins

#if defined( ESP8266 )
const uint8_t PIN_OUT[NUM_CH] = { 15, 16, 12, 13, 14 };
const uint8_t PIN_I2C_SDA = 4;
const uint8_t PIN_I2C_SCL = 5;
#else
const uint8_t PIN_OUT[NUM_CH] = { 4, 5, 6, 7, 15 };
const uint8_t PIN_I2C_SDA = 8;
const uint8_t PIN_I2C_SCL = 9;
#endif

// ---------------------------------------------------------------- PWM

float duty[NUM_CH] = { 0, 0, 0, 0, 0 }; // percent, 0.0 to 100.0
uint32_t pwmMax = 0;                    // count for 100 %
uint8_t pwmBits = 0;                    // ESP32 only
#if defined( ESP8266 ) && STAGGER_PHASES
uint32_t periodCcys = 0; // PWM period in CPU cycles
uint8_t pwmRunning = 0;  // bit per channel: its waveform is running
#endif
uint32_t lastCommandMs = 0;
bool failsafeTripped = false;
uint32_t setCount = 0;

// All outputs low, before anything else runs. Until this point the pins are inputs and
// the 10k gate pull-downs hold the MOSFETs off.
void outputsOffNow() {
    for( uint8_t i = 0; i < NUM_CH; i++ ) {
        digitalWrite( PIN_OUT[i], LOW );
        pinMode( PIN_OUT[i], OUTPUT );
        digitalWrite( PIN_OUT[i], LOW );
    }
}

void pwmBegin() {
#if defined( ESP8266 )
    // The ESP8266 core's PWM runs on timer1 and can't go finer than its clock allows.
    // A range of 10000 maps one count to 0.01 %, so the float is never what limits it.
    pwmMax = 10000;
#if STAGGER_PHASES
    // The core's default PWM generator starts every pin at the same point in the period.
    // The phase-locked generator lets each waveform start at an offset to a running one,
    // and keeps that phase when the duty changes.
    enablePhaseLockedWaveform();
    periodCcys = microsecondsToClockCycles( 1000000UL ) / PWM_FREQ_HZ;
#else
    analogWriteFreq( PWM_FREQ_HZ );
    analogWriteRange( pwmMax );
#endif
#else
    // LEDC counts at 80 MHz, so resolution is the largest bit count that fits the period,
    // capped one bit below the timer's maximum (14 on the S3). At the maximum width a duty
    // of 2^bits (fully on) overflows the timer and the output drops to 0 %, so the top
    // usable value would be 2^14-2. One bit less keeps 0..2^bits all valid: at 1 kHz that is
    // still 8192 steps (0.012 %).
    pwmBits = 1;
    while( pwmBits < SOC_LEDC_TIMER_BIT_WIDTH - 1 && ( 80000000UL >> ( pwmBits + 1 ) ) >= PWM_FREQ_HZ )
        pwmBits++;
    pwmMax = 1UL << pwmBits;
    for( uint8_t i = 0; i < NUM_CH; i++ ) {
        if( !ledcAttach( PIN_OUT[i], PWM_FREQ_HZ, pwmBits ) ) {
            Serial.printf( "LEDC attach failed on GPIO%u\n", PIN_OUT[i] );
        }
        ledcWrite( PIN_OUT[i], 0 );
    }
#endif
    Serial.printf( "PWM %lu Hz, %lu steps\n", (unsigned long)PWM_FREQ_HZ, (unsigned long)pwmMax );
}

uint32_t dutyToCount( float pct ) { return (uint32_t)lroundf( pct * pwmMax / 100.0f ); }

void applyChannel( uint8_t ch ) {
    uint32_t n = dutyToCount( duty[ch] );
#if defined( ESP8266 )
    // 0 and 100 % are plain logic levels, which stops the waveform for that pin.
#if STAGGER_PHASES
    const uint8_t bit = 1 << ch;
    if( n == 0 || n >= pwmMax ) {
        digitalWrite( PIN_OUT[ch], n ? HIGH : LOW );
        pwmRunning &= ~bit;
        return;
    }
    const uint32_t high = (uint32_t)( (uint64_t)periodCcys * n / pwmMax );
    const uint32_t low = periodCcys - high;
    if( pwmRunning & bit ) {
        // Already running: the new duty takes effect at the next period, phase unchanged.
        startWaveformClockCycles( PIN_OUT[ch], high, low, 0, -1, 0, true );
        return;
    }
    // Starting: place channel ch at ch/NUM_CH of the period, measured against any channel
    // that is already running. With none running, this one sets the reference.
    int8_t ref = -1;
    uint32_t offset = 0;
    for( uint8_t j = 0; j < NUM_CH; j++ ) {
        if( pwmRunning & ( 1 << j ) ) {
            ref = PIN_OUT[j];
            offset = (uint32_t)( (uint64_t)periodCcys * ( ( ch + NUM_CH - j ) % NUM_CH ) / NUM_CH );
            break;
        }
    }
    startWaveformClockCycles( PIN_OUT[ch], high, low, 0, ref, offset, true );
    pwmRunning |= bit;
#else
    if( n == 0 )
        digitalWrite( PIN_OUT[ch], LOW );
    else if( n >= pwmMax )
        digitalWrite( PIN_OUT[ch], HIGH );
    else
        analogWrite( PIN_OUT[ch], n );
#endif
#else
    ledcWrite( PIN_OUT[ch], n ); // 0 = off, 2^bits = fully on (valid because bits < timer width)
#endif
}

// Returns false if the value isn't a number. Out-of-range values are clamped.
bool setDuty( uint8_t ch, float pct ) {
    if( isnan( pct ) || isinf( pct ) )
        return false;
    if( pct < 0 )
        pct = 0;
    if( pct > 100 )
        pct = 100;
    duty[ch] = roundf( pct * 100.0f ) / 100.0f; // keep two decimals
    applyChannel( ch );
    return true;
}

void allOff() {
    for( uint8_t i = 0; i < NUM_CH; i++ )
        setDuty( i, 0 );
}

void serviceFailsafe() {
    if( FAILSAFE_TIMEOUT_S == 0 || failsafeTripped )
        return;
    if( millis() - lastCommandMs < FAILSAFE_TIMEOUT_S * 1000UL )
        return;
    bool anyOn = false;
    for( uint8_t i = 0; i < NUM_CH; i++ )
        anyOn |= duty[i] > 0;
    if( anyOn ) {
        Serial.println( F( "Failsafe: no command received, all outputs off" ) );
        allOff();
    }
    failsafeTripped = true;
}

// ---------------------------------------------------------------- display

#if USE_OLED
U8G2_SH1106_128X64_NONAME_F_HW_I2C oled( OLED_ROTATION, U8X8_PIN_NONE, PIN_I2C_SCL, PIN_I2C_SDA );
#endif
uint32_t lastDisplayMs = 0;

// ---------------------------------------------------------------- case sensor
//
// Optional AHT10/AHT20 on the OLED's I2C bus (address 0x38), for the
// temperature inside the case: the MOSFETs carry the whole Peltier current and
// overheat if the fan stops (2026-12-18: a wire jammed it). A reading every
// 5 s: start a measurement, read it 100 ms later. Missing sensor: boxTempC
// stays NAN and it's retried every 30 s. It's in /api/state as box_temp_c and
// as the health temperature, for the controller to act on.
const uint8_t AHT_ADDR = 0x38;
float boxTempC = NAN;
float boxRh = NAN;
bool ahtOk = false;
bool ahtMeasuring = false;
uint32_t ahtLastMs = 0;
uint32_t ahtStartMs = 0;
uint8_t ahtLastErr = 0;

bool ahtWrite3( uint8_t a, uint8_t b, uint8_t c ) {
    Wire.beginTransmission( AHT_ADDR );
    Wire.write( a );
    Wire.write( b );
    Wire.write( c );
    ahtLastErr = Wire.endTransmission();
    return ahtLastErr == 0;
}

int ahtStatus() {
    if( Wire.requestFrom( AHT_ADDR, (uint8_t)1 ) != 1 )
        return -1;
    return Wire.read();
}

void serviceAht() {
    const uint32_t now = millis();
    if( !ahtMeasuring ) {
        if( ahtLastMs != 0 && now - ahtLastMs < ( ahtOk ? 5000UL : 30000UL ) )
            return;
        ahtLastMs = now;
        bool ok = true;
        const char *step = "measure";
        if( !ahtOk ) {
            // AHT10s initialise with 0xE1, AHT20s (and some "AHT10"s) with 0xBE
            const int st = ahtStatus();
            if( st < 0 ) {
                ok = false;
                step = "status read";
            } else if( !( st & 0x08 ) ) {
                ok = ahtWrite3( 0xE1, 0x08, 0x00 ) || ahtWrite3( 0xBE, 0x08, 0x00 );
                step = "init";
                if( ok )
                    delay( 10 );
            }
        }
        if( ok )
            ok = ahtWrite3( 0xAC, 0x33, 0x00 );
        if( ok ) {
            ahtMeasuring = true;
            ahtStartMs = now;
        } else {
            static bool logged = false;
            if( ahtOk || !logged )
                Serial.printf( "AHT at 0x38: %s failed (I2C error %u)\n", step, ahtLastErr );
            logged = true;
            ahtOk = false;
            boxTempC = boxRh = NAN;
        }
        return;
    }
    if( now - ahtStartMs < 100 )
        return;
    ahtMeasuring = false;
    uint8_t b[6] = {};
    const bool got = Wire.requestFrom( AHT_ADDR, (uint8_t)6 ) == 6;
    for( int i = 0; got && i < 6; i++ )
        b[i] = Wire.read();
    if( !got || ( b[0] & 0x80 ) ) {
        ahtOk = false;
        boxTempC = boxRh = NAN;
        return;
    }
    const uint32_t h = ( (uint32_t)b[1] << 12 ) | ( (uint32_t)b[2] << 4 ) | ( b[3] >> 4 );
    const uint32_t t = ( (uint32_t)( b[3] & 0x0F ) << 16 ) | ( (uint32_t)b[4] << 8 ) | b[5];
    if( !ahtOk )
        Serial.println( "AHT found" );
    ahtOk = true;
    boxRh = h * 100.0f / 1048576.0f;
    boxTempC = t * 200.0f / 1048576.0f - 50.0f;
}

void updateDisplay() {
#if USE_OLED
    oled.clearBuffer();
    oled.setFont( u8g2_font_6x12_tf );
    char buf[16];
    for( uint8_t i = 0; i < NUM_CH; i++ ) {
        int y = 1 + i * 13; // top of the row
        oled.setCursor( 0, y + 10 );
        oled.print( i );
        // Bar from x=9 to x=80
        oled.drawFrame( 9, y + 1, 72, 10 );
        int w = (int)lroundf( duty[i] * 70.0f / 100.0f );
        if( w > 0 )
            oled.drawBox( 10, y + 2, w, 8 );
        snprintf( buf, sizeof( buf ), "%6.2f%%", duty[i] );
        oled.drawStr( 128 - oled.getStrWidth( buf ), y + 10, buf );
    }
    // Small marker in the top right corner while WiFi is down, solid when the failsafe tripped
    if( failsafeTripped )
        oled.drawBox( 124, 0, 4, 4 );
    else if( WiFi.status() != WL_CONNECTED && ( millis() / 500 ) % 2 )
        oled.drawFrame( 124, 0, 4, 4 );
    oled.sendBuffer();
#endif
}

void showMessage( const char *l1, const char *l2 ) {
#if USE_OLED
    oled.clearBuffer();
    oled.setFont( u8g2_font_7x13_tf );
    oled.drawStr( 0, 20, l1 );
    oled.drawStr( 0, 40, l2 );
    oled.sendBuffer();
#endif
}

// ---------------------------------------------------------------- WiFi

WebServerT server( 80 );
uint32_t lastWifiCheckMs = 0;
uint32_t lastWifiBeginMs = 0;
bool wasConnected = false;
bool mdnsStarted = false;

void wifiBegin() {
    WiFi.disconnect();
#if USE_STATIC_IP
    WiFi.config( STATIC_IP, STATIC_GATEWAY, STATIC_SUBNET, STATIC_DNS );
#endif
    WiFi.begin( WIFI_SSID, WIFI_PASSWORD );
    lastWifiBeginMs = millis();
}

void serviceWifi() {
    if( millis() - lastWifiCheckMs < 1000 )
        return;
    lastWifiCheckMs = millis();
    bool connected = WiFi.status() == WL_CONNECTED;
    if( connected && !wasConnected ) {
        Serial.printf( "WiFi connected: %s  RSSI %d dBm\n", WiFi.localIP().toString().c_str(), WiFi.RSSI() );
        if( !mdnsStarted && MDNS.begin( HOSTNAME ) ) {
            MDNS.addService( "http", "tcp", 80 );
            mdnsStarted = true;
        }
    } else if( !connected && wasConnected ) {
        Serial.println( F( "WiFi lost, reconnecting" ) );
    }
    wasConnected = connected;
    // The core retries on its own; start over if that hasn't worked within 30 s.
    if( !connected && millis() - lastWifiBeginMs > 30000 ) {
        Serial.println( F( "WiFi: restarting connection" ) );
        wifiBegin();
    }
}

// ---------------------------------------------------------------- web

const char INDEX_HTML[] PROGMEM = R"rawliteral(<!DOCTYPE html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>PWM switcher</title>
<style>
body{font-family:system-ui,sans-serif;background:#111;color:#eee;margin:0;padding:16px}
h1{font-size:1.2em;margin:0 0 12px}
.c{background:#222;border-radius:8px;padding:12px;margin-bottom:10px;display:grid;
 grid-template-columns:6em 1fr 6.5em 4em;gap:10px;align-items:center}
.n{color:#9ab}.n small{display:block;color:#666}
input[type=range]{width:100%;accent-color:#f59e0b}
input[type=number]{width:100%;background:#111;color:#eee;border:1px solid #444;border-radius:4px;padding:4px;font-size:1em}
button{background:#333;color:#eee;border:1px solid #555;border-radius:4px;padding:6px 10px;font-size:1em;cursor:pointer}
button.off{background:#7f1d1d;border-color:#b91c1c}
.d{font-size:1.4em;font-weight:600;text-align:right}
#s{color:#777;font-size:.8em;margin-top:12px}
</style></head><body>
<h1>PWM switcher</h1><div id="g"></div>
<button class="off" onclick="allOff()">All off</button>
<div id="s"></div>
<script>
let built=false,editing={};
function build(chs){
 document.getElementById('g').innerHTML=chs.map(c=>
  `<div class="c"><div class="n">${c.ch}: ${c.name}<small>GPIO${c.pin}</small></div>`+
  `<input type="range" id="r${c.ch}" min="0" max="100" step="0.1">`+
  `<input type="number" id="v${c.ch}" min="0" max="100" step="0.1">`+
  `<div class="d" id="d${c.ch}"></div></div>`).join('');
 chs.forEach(c=>{
  const r=document.getElementById('r'+c.ch),v=document.getElementById('v'+c.ch);
  r.oninput=()=>{editing[c.ch]=true;v.value=r.value;};
  r.onchange=()=>{send(c.ch,r.value);};
  v.onfocus=()=>{editing[c.ch]=true;};
  v.onchange=()=>{send(c.ch,v.value);};
  v.onkeydown=e=>{if(e.key==='Enter')v.blur();};
  v.onblur=()=>{editing[c.ch]=false;};
 });
 built=true;
}
function show(d){
 if(!built)build(d.channels);
 d.channels.forEach(c=>{
  document.getElementById('d'+c.ch).textContent=c.duty.toFixed(1)+'%';
  if(!editing[c.ch]){
   document.getElementById('r'+c.ch).value=c.duty;
   document.getElementById('v'+c.ch).value=c.duty.toFixed(2);
  }
 });
 document.getElementById('s').textContent=`${d.freq_hz} Hz · ${d.steps} steps · uptime ${d.uptime_s} s · RSSI ${d.rssi} dBm`+
  (d.failsafe_s?` · failsafe ${d.failsafe_s} s${d.failsafe_tripped?' (tripped)':''}`:'')+
  (d.box_temp_c!=null?` · case ${d.box_temp_c.toFixed(1)} \u00b0C ${d.box_rh.toFixed(0)}% RH`:'')+
  (d.health?` · RAM free ${(d.health.heap_free/1024).toFixed(1)} KB (min ${(d.health.heap_min/1024).toFixed(1)}, largest block ${(d.health.heap_largest/1024).toFixed(1)}) · last reset: ${d.health.reset_reason}`:'');
}
async function send(ch,val){
 try{
  const r=await fetch(`/api/set?ch=${ch}&duty=${encodeURIComponent(val)}`,{method:'POST',cache:'no-store'});
  editing[ch]=false;show(await r.json());
 }catch(e){document.getElementById('s').textContent='connection lost';}
}
async function allOff(){
 try{show(await (await fetch('/api/off',{method:'POST',cache:'no-store'})).json());}catch(e){}
}
async function tick(){
 try{show(await (await fetch('/api/state',{cache:'no-store'})).json());}
 catch(e){document.getElementById('s').textContent='connection lost';}
}
tick();setInterval(tick,1000);
</script></body></html>)rawliteral";

void addCommonHeaders() {
    server.sendHeader( "Access-Control-Allow-Origin", "*" );
    server.sendHeader( "Cache-Control", "no-store" );
}

void sendState() {
    String s;
    s.reserve( 700 );
    s += F( "{\"device\":\"" );
    s += HOSTNAME;
    s += F( "\",\"uptime_s\":" );
    s += millis() / 1000;
    s += F( ",\"rssi\":" );
    s += WiFi.RSSI();
    s += F( ",\"freq_hz\":" );
    s += PWM_FREQ_HZ;
    s += F( ",\"steps\":" );
    s += pwmMax;
    s += F( ",\"failsafe_s\":" );
    s += FAILSAFE_TIMEOUT_S;
    s += F( ",\"failsafe_tripped\":" );
    s += failsafeTripped ? F( "true" ) : F( "false" );
    s += F( ",\"set_count\":" );
    s += setCount;
    s += F( ",\"channels\":[" );
    for( uint8_t i = 0; i < NUM_CH; i++ ) {
        if( i )
            s += ',';
        s += F( "{\"ch\":" );
        s += i;
        s += F( ",\"name\":\"" );
        s += CHANNEL_NAMES[i];
        s += F( "\",\"pin\":" );
        s += PIN_OUT[i];
        s += F( ",\"duty\":" );
        s += String( duty[i], 2 );
        s += F( ",\"count\":" );
        s += dutyToCount( duty[i] );
        s += '}';
    }
    s += F( "],\"box_temp_c\":" );
    s += isnan( boxTempC ) ? String( "null" ) : String( boxTempC, 2 );
    s += F( ",\"box_rh\":" );
    s += isnan( boxRh ) ? String( "null" ) : String( boxRh, 1 );
    s += F( ",\"health\":" );
    s += healthJson( boxTempC );
    s += '}';
    addCommonHeaders();
    server.send( 200, "application/json", s );
}

void handleState() { sendState(); }

void sendError( const String &msg ) {
    addCommonHeaders();
    server.send( 400, "application/json", String( F( "{\"error\":\"" ) ) + msg + F( "\"}" ) );
}

// Strict float parse: the whole string must be a number.
bool parseFloatArg( const String &txt, float &out ) {
    const char *p = txt.c_str();
    char *end = nullptr;
    out = strtof( p, &end );
    if( end == p )
        return false;
    while( *end == ' ' )
        end++;
    return *end == '\0' && !isnan( out ) && !isinf( out );
}

void noteCommand() {
    lastCommandMs = millis();
    failsafeTripped = false;
    setCount++;
}

void handleSet() {
    // Form 1: ch=N&duty=F (ch may be "all")
    if( server.hasArg( "duty" ) ) {
        float v;
        if( !parseFloatArg( server.arg( "duty" ), v ) ) {
            sendError( F( "duty must be a number 0.0-100.0" ) );
            return;
        }
        if( !server.hasArg( "ch" ) ) {
            sendError( F( "missing ch=0..4 or ch=all" ) );
            return;
        }
        String chs = server.arg( "ch" );
        if( chs == "all" ) {
            for( uint8_t i = 0; i < NUM_CH; i++ )
                setDuty( i, v );
        } else {
            char *end = nullptr;
            long ch = strtol( chs.c_str(), &end, 10 );
            if( end == chs.c_str() || *end || ch < 0 || ch >= NUM_CH ) {
                sendError( F( "ch must be 0..4 or all" ) );
                return;
            }
            setDuty( (uint8_t)ch, v );
        }
        noteCommand();
        sendState();
        return;
    }
    // Form 2: d0=F&d1=F... (any subset). Validate everything before changing anything.
    float vals[NUM_CH];
    bool have[NUM_CH] = { false };
    bool any = false;
    for( uint8_t i = 0; i < NUM_CH; i++ ) {
        String key = String( 'd' ) + i;
        if( !server.hasArg( key ) )
            continue;
        if( !parseFloatArg( server.arg( key ), vals[i] ) ) {
            sendError( key + F( " must be a number 0.0-100.0" ) );
            return;
        }
        have[i] = any = true;
    }
    if( !any ) {
        sendError( F( "use ch=N&duty=F or d0=F&d1=F..." ) );
        return;
    }
    for( uint8_t i = 0; i < NUM_CH; i++ )
        if( have[i] )
            setDuty( i, vals[i] );
    noteCommand();
    sendState();
}

void handleOff() {
    allOff();
    noteCommand();
    sendState();
}

void handleDuty() {
    addCommonHeaders();
    if( !server.hasArg( "ch" ) ) {
        server.send( 400, "text/plain", "missing ch=0..4\n" );
        return;
    }
    int ch = server.arg( "ch" ).toInt();
    if( ch < 0 || ch >= NUM_CH ) {
        server.send( 400, "text/plain", "ch must be 0..4\n" );
        return;
    }
    server.send( 200, "text/plain", String( duty[ch], 2 ) );
}

void handleRoot() {
    addCommonHeaders();
    server.send_P( 200, "text/html", INDEX_HTML );
}

// ---------------------------------------------------------------- setup / loop

void setup() {
    outputsOffNow(); // first thing: gates low
    Serial.begin( 115200 );
    Serial.println();
    Serial.println( F( "PWM switcher starting, all outputs off" ) );
    pwmBegin();
    allOff();

#if USE_OLED
    oled.begin();
    oled.setBusClock( 400000 );
    showMessage( "PWM switcher", "WiFi..." );
#else
    Wire.begin( PIN_I2C_SDA, PIN_I2C_SCL ); // for the case sensor
#endif

    WiFi.persistent( false );
#if defined( ESP8266 )
    WiFi.mode( WIFI_STA );
    WiFi.setSleepMode( WIFI_NONE_SLEEP );
    WiFi.hostname( HOSTNAME );
#else
    WiFi.setHostname( HOSTNAME );
    WiFi.mode( WIFI_STA );
    WiFi.setSleep( false );
#endif
    WiFi.setAutoReconnect( true );
    wifiBegin();

    server.on( "/", handleRoot );
    server.on( "/api/state", handleState );
    server.on( "/api/set", handleSet );
    server.on( "/api/off", handleOff );
    server.on( "/api/duty", handleDuty );
    server.onNotFound( []() { server.send( 404, "text/plain", "not found\n" ); } );
    server.begin();

    // Show the IP address for a few seconds if WiFi comes up quickly
    uint32_t t0 = millis();
    while( WiFi.status() != WL_CONNECTED && millis() - t0 < 10000 )
        delay( 100 );
    if( WiFi.status() == WL_CONNECTED ) {
        showMessage( WiFi.localIP().toString().c_str(), HOSTNAME );
        delay( 3000 );
    }
    lastCommandMs = millis();
}

void loop() {
    healthTick();
    serviceWifi();
    server.handleClient();
#if defined( ESP8266 )
    if( mdnsStarted )
        MDNS.update();
#endif
    serviceFailsafe();
    serviceAht();
    if( millis() - lastDisplayMs >= 250 ) {
        lastDisplayMs = millis();
        updateDisplay();
    }
}
