set -e
apk=app/build/outputs/apk/debug/app-debug.apk
python3 startup-test/run.py before/$apk --old
python3 startup-test/run.py $apk --old
python3 startup-test/run.py $apk --times
