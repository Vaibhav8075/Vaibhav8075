# Vaibhav Goel

Computer science student at VIT Vellore, graduating in May 2028. I build machine-learning systems and the web applications around them. Most recently I was a software engineering intern at DCM Shriram, where I shipped a call-audit platform to production.

**Open to software engineering and machine-learning internships.**

[Portfolio](https://www.vaibhavgoel.dev) &nbsp;|&nbsp; [Résumé](https://www.vaibhavgoel.dev/Vaibhav-Goel-Resume.pdf) &nbsp;|&nbsp; [LinkedIn](https://www.linkedin.com/in/vaibhav-goel-23983b344)

## Experience

| Company | Role | Period |
|:--|:--|:--|
| **DCM Shriram** | Software Engineering Intern | May to July 2026 |
| **MossX** | Frontend Developer | June 2025 to July 2026 |
| **Aarvasa** | Frontend Developer Intern | January to May 2026 |
| **Team Sammard**, VIT rocket team | Software Team Member | May to October 2025 |

## Selected projects

| Project | Result |
|:--|:--|
| **[Road scene segmentation](https://www.vaibhavgoel.dev/work/road-segmentation)**<br>Labels every pixel of a street photo. PyTorch, SegFormer | Raised accuracy on Indian roads from 0.682 to 0.867 mIoU |
| **[Call audit platform](https://www.vaibhavgoel.dev/work/call-audit-platform)**<br>Transcribes and scores support calls. React, FastAPI, PostgreSQL, Whisper | In production at DCM Shriram |
| **[Bearing fault diagnosis](https://www.vaibhavgoel.dev/work/physics-1d-cnn)**<br>Tests 12 models without data leakage. PyTorch, scikit-learn | The same network scores 99.9 macro-F1 on bearings it knows, but 39.9 on new ones |
| **[Banking call intelligence](https://www.vaibhavgoel.dev/work/banking-call-intelligence)**<br>Reads a caller's intent and risk. DistilBERT, Whisper, FastAPI | 0.938 macro-F1 for intent on held-out text |
| **[Memory-safe C++ compiler](https://github.com/Vaibhav8075/java-safe-cpp)**<br>Compiler and virtual machine for a small subset of C++. C++17 | Adds null checks, bounds checks and reference counting automatically |
| **[Fire detection on an ESP32](https://www.vaibhavgoel.dev/work/iot-fire-detection)**<br>Combines five sensors with a Random Forest. Python, scikit-learn, Flask | 87% accuracy on recordings it had never seen |

### Road segmentation on Indian streets

A model trained only on Cityscapes, which is mostly German streets, struggled in India. Training the same network on both datasets improved every class without lowering its Cityscapes score.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/dark/indian-roads.svg">
  <img src="assets/light/indian-roads.svg" width="100%" alt="IoU per class on Indian roads, trained on Cityscapes only and then on Cityscapes plus Indian roads. Sidewalk 29.3 to 78.7, traffic sign 48.0 to 71.5, pedestrian 63.0 to 81.4, vehicle 80.5 to 92.5, background 92.6 to 97.8, road 95.5 to 98.4.">
</picture>

<sub>IoU per class (%) on test images the model never saw. Mean of three training runs.</sub>

## Skills

| Area | Tools |
|:--|:--|
| **Languages** | Python, C++, JavaScript, TypeScript |
| **Machine learning** | PyTorch, scikit-learn, DistilBERT, Whisper, ONNX |
| **Backend** | FastAPI, Node.js, PostgreSQL, REST APIs |
| **Frontend** | React, Next.js, Tailwind CSS |
| **Systems** | Linux, Docker, Nginx, ESP32 |
