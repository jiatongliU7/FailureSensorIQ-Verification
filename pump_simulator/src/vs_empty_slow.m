function a=vs_empty_slow()
a=struct('time_s',[],'values',struct(),'source','not_generated_steady_case','reason','V8-CASE-v2.0 returns steady values and actual fast-window waveforms; no 1800 s integration or replicated samples');
end
