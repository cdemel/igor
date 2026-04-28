#include <iostream>
#include <string>
#include <vector>
#include <curl/curl.h>
#include <alsa/asoundlib.h>
#include <pocketsphinx.h>

// Curl wrapper to trigger the Whisper server
void wake_server() {
    CURL *curl;
    CURLcode res;

    curl_global_init(CURL_GLOBAL_DEFAULT);
    curl = curl_easy_init();
    if(curl) {
        curl_easy_setopt(curl, CURLOPT_URL, "http://localhost:5001/wake");
        curl_easy_setopt(curl, CURLOPT_POSTFIELDS, "");
        
        std::cout << "[Listener] Sending wake signal..." << std::endl;
        res = curl_easy_perform(curl);
        
        if(res != CURLE_OK)
            std::cerr << "\n[Listener] curl_easy_perform() failed: " << curl_easy_strerror(res) << std::endl;
        else
            std::cout << "\n[Listener] Wake signal sent successfully." << std::endl;
            
        curl_easy_cleanup(curl);
    }
    curl_global_cleanup();
}

int main(int argc, char *argv[]) {
    std::cout << "[Listener] Initializing Igor wake-word listener." << std::endl;

    // 1. Initialize PocketSphinx Config
    // This assumes PocketSphinx 5+ API.
    ps_config_t *config = ps_config_init(NULL);
    if (!config) {
        std::cerr << "Failed to initialize pocketsphinx config" << std::endl;
        return 1;
    }
    
    // Set custom dictionary for "Hey Igor" phonemes and configure Keyword Spotting
    ps_config_set_str(config, "hmm", "/usr/share/pocketsphinx/model/en-us/en-us");
    ps_config_set_str(config, "dict", "custom.dict");
    ps_config_set_str(config, "keyphrase", "hey igor");
    ps_config_set_float(config, "kws_threshold", 1e-20); // Adjust this threshold if it's too sensitive or insensitive

    // 2. Initialize Decoder
    ps_decoder_t *ps = ps_init(config);
    if (ps == NULL) {
        std::cerr << "Failed to initialize pocketsphinx decoder! Ensure English models are installed." << std::endl;
        ps_config_free(config);
        return 1;
    }
    
    ps_config_free(config); // Decoder holds its own reference to the config if needed

    // 3. Initialize ALSA Mic Capture
    int err;
    snd_pcm_t *capture_handle;
    
    if ((err = snd_pcm_open(&capture_handle, "plughw:0,0", SND_PCM_STREAM_CAPTURE, 0)) < 0) {
        std::cerr << "Cannot open ALSA audio device plughw:0,0: " << snd_strerror(err) << std::endl;
        return 1;
    }

    // Configure for 16kHz, 1 channel, 16-bit LE (what PocketSphinx expects)
    if ((err = snd_pcm_set_params(capture_handle,
                                  SND_PCM_FORMAT_S16_LE,
                                  SND_PCM_ACCESS_RW_INTERLEAVED,
                                  1,
                                  16000,
                                  1,
                                  500000)) < 0) {
        std::cerr << "Cannot set ALSA parameters: " << snd_strerror(err) << std::endl;
        return 1;
    }

    std::cout << "[Listener] Listening for 'Hey, Igor'..." << std::endl;

    // Buffer for 2048 samples (~128ms)
    std::vector<int16_t> buffer(2048);

    ps_start_utt(ps);

    bool in_speech = false;

    // 4. Capture & Process Loop
    while (true) {
        snd_pcm_sframes_t frames = snd_pcm_readi(capture_handle, buffer.data(), buffer.size());
        
        if (frames < 0) {
            std::cerr << "ALSA read error: " << snd_strerror(frames) << std::endl;
            snd_pcm_recover(capture_handle, frames, 0);
            continue;
        }

        // Process audio chunk with Hidden Markov Model via PocketSphinx
        ps_process_raw(ps, buffer.data(), frames, FALSE, FALSE);

        // Check if keyword was spotted
        char const *hyp = ps_get_hyp(ps, NULL);
        if (hyp != NULL) {
            std::cout << "[Listener] Wakeword '" << hyp << "' detected!" << std::endl;
            
            // Release the microphone so the Whisper server can use it
            snd_pcm_close(capture_handle);

            // Trigger the actual Whisper server
            wake_server();

            // Re-open the microphone
            if ((err = snd_pcm_open(&capture_handle, "plughw:0,0", SND_PCM_STREAM_CAPTURE, 0)) < 0) {
                std::cerr << "Cannot re-open ALSA audio device: " << snd_strerror(err) << std::endl;
                break;
            }
            if ((err = snd_pcm_set_params(capture_handle, SND_PCM_FORMAT_S16_LE, SND_PCM_ACCESS_RW_INTERLEAVED, 1, 16000, 1, 500000)) < 0) {
                std::cerr << "Cannot set ALSA parameters: " << snd_strerror(err) << std::endl;
                break;
            }

            // Restart the utterance detection loop
            ps_end_utt(ps);
            ps_start_utt(ps);
            std::cout << "[Listener] Resuming listening..." << std::endl;
        }
    }

    // Cleanup (unreachable in infinite loop, but good practice)
    ps_end_utt(ps);
    ps_free(ps);
    snd_pcm_close(capture_handle);

    return 0;
}
