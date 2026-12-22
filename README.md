<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/dark/street.svg">
  <img src="assets/light/street.svg" width="100%" alt="Vaibhav Goel. An illustrated Indian street: the left half is a line drawing, the right half is coloured by class (road, vehicle, pedestrian, sidewalk, traffic sign, background), the way my road segmentation model labels a photo.">
</picture>

I'm a third-year computer science student at VIT Vellore. I build machine-learning systems and the web apps around them, and I like finding out where a model stops working. In summer 2026 I interned at DCM Shriram, where I shipped a call-audit system to production.

I'm looking for software engineering and ML internships.

**[Portfolio](https://www.vaibhavgoel.dev)** &nbsp;&nbsp; **[Résumé](https://www.vaibhavgoel.dev/Vaibhav-Goel-Resume.pdf)** &nbsp;&nbsp; **[LinkedIn](https://www.linkedin.com/in/vaibhav-goel-23983b344)**

## Teaching a road model about Indian streets

A segmentation model trained only on Cityscapes, which is mostly German streets, scored 0.682 mIoU on Indian roads. Sidewalks were its weakest class. Training the same SegFormer-B2 on both datasets raised that to 0.867 without hurting the Cityscapes score. Each figure is the mean of three training runs, on test images the model never saw.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/dark/indian-roads.svg">
  <img src="assets/light/indian-roads.svg" width="100%" alt="IoU per class on Indian roads, trained on Cityscapes only and then on Cityscapes plus Indian roads. Sidewalk 29.3 to 78.7, traffic sign 48.0 to 71.5, pedestrian 63.0 to 81.4, vehicle 80.5 to 92.5, background 92.6 to 97.8, road 95.5 to 98.4.">
</picture>

Accuracy per class (IoU, %) on Indian roads. **[Read the case study](https://www.vaibhavgoel.dev/work/road-segmentation)**

## The 99.9% that wasn't

Papers on finding motor-bearing faults from vibration often report about 99% accuracy. My 1D-CNN gets there too, as long as it's tested on bearings it was trained on. Here is the same network as the tests get stricter. When the defect sizes were new, a plain Random Forest beat it, with 60.7.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/dark/bearing-tests.svg">
  <img src="assets/light/bearing-tests.svg" width="100%" alt="Macro-F1 of the same network under four tests. Bearings it has seen at a new load, 99.9. Defect sizes it has never seen, 44.8. Bearings it has never seen, 39.9, where random guessing scores 33.3. Trained on artificial damage and tested on real damage, 35.1.">
</picture>

Macro-F1 (%). **[Read the case study](https://www.vaibhavgoel.dev/work/physics-1d-cnn)**

## A C++ that catches memory bugs

A compiler and virtual machine for a small, safe subset of C++, written from scratch in C++17. The compiler adds the null and bounds checks, and memory is freed automatically by reference counting.

```console
$ jscpp run examples/bounds.cppsafe
10
Runtime Error:
ArrayIndexOutOfBoundsException: index 5, length 3
    at line 7 in main() (instruction 20)
```

**[See the code](https://github.com/Vaibhav8075/java-safe-cpp)**

## More projects

- **[Fire detection on an ESP32](https://www.vaibhavgoel.dev/work/iot-fire-detection)** combines five sensors with a Random Forest that caught 98% of fires in testing.
- **[Agentic Ledger](https://www.vaibhavgoel.dev/work/agentic-ledger)** has four agents that help small merchants spot fake payment claims and plan supplier bills.
- **[Call Audit Platform](https://www.vaibhavgoel.dev/work/call-audit-platform)** transcribes and scores support calls. It's the system I shipped at DCM Shriram.

## Where I've worked

| Where | Role | When |
|:--|:--|:--|
| **DCM Shriram** | Software engineering intern | May to July 2026 |
| **MossX** | Frontend developer | June 2025 to July 2026 |
| **Aarvasa** | Frontend developer intern | January to May 2026 |
| **Team Sammard**, VIT's rocket team | Ground station software | May to October 2025 |

<sub>[My GitHub activity in 3D](https://vaibhav8075.github.io/Vaibhav8075/). © Vaibhav Goel, all rights reserved.</sub>
