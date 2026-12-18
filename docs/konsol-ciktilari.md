# Konsol çıktıları

Bu dosya `scripts/kanit-topla.sh` ile 2026-12-14 20:51 UTC tarihinde Azure Cloud Shell'de üretildi.
Renk kodları temizlenmiş, abonelik kimliği maskelenmiştir.

## Azure kaynakları

### az group show -n rg-proje9 --query {ad:name,bolge:location,durum:properties.provisioningState} -o table

```
Ad         Bolge          Durum
---------  -------------  ---------
rg-proje9  swedencentral  Succeeded
```

### az resource list -g rg-proje9 --query [].{ad:name,tur:type,bolge:location} -o table

```
Ad                  Tur                                         Bolge
------------------  ------------------------------------------  -------------
proje9acr231118062  Microsoft.ContainerRegistry/registries      swedencentral
aks-proje9          Microsoft.ContainerService/managedClusters  swedencentral
```

### az aks show -g rg-proje9 -n aks-proje9 --query {ad:name,bolge:location,kubernetes:kubernetesVersion,katman:sku.tier,durum:powerState.code,dugum_rg:nodeResourceGroup} -o table

```
Ad          Bolge          Kubernetes    Katman    Durum    Dugum_rg
----------  -------------  ------------  --------  -------  -------------------------------------
aks-proje9  swedencentral  1.36          Free      Running  MC_rg-proje9_aks-proje9_swedencentral
```

### az aks nodepool list -g rg-proje9 --cluster-name aks-proje9 --query [].{havuz:name,vm:vmSize,adet:count,disk:osDiskType,mod:mode} -o table

```
Havuz      Vm                 Adet    Disk     Mod
---------  -----------------  ------  -------  ------
nodepool1  Standard_B2als_v2  2       Managed  System
```

### az acr show -n proje9acr231118062 --query {ad:name,sku:sku.name,admin:adminUserEnabled,sunucu:loginServer} -o table

```
Ad                  Sku    Admin    Sunucu
------------------  -----  -------  -----------------------------
proje9acr231118062  Basic  False    proje9acr231118062.azurecr.io
```

### az acr repository show-tags -n proje9acr231118062 --repository demo-api --orderby time_desc -o table

```
Result
--------
198863b
ca303b3
```

### az acr token list -r proje9acr231118062 --query [].{ad:name,durum:status,kapsam:scopeMapId} -o table

```
Ad              Durum    Kapsam
--------------  -------  -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
github-actions  enabled  /subscriptions/<abonelik-kimligi>/resourceGroups/rg-proje9/providers/Microsoft.ContainerRegistry/registries/proje9acr231118062/scopeMaps/github-actions-scope-map
```

### az consumption budget list --query [].{ad:name,tutar:amount,donem:timeGrain} -o table

```
WARNING: This command is in preview and under development. Reference and support levels: https://aka.ms/CLI_refstatus
Ad            Tutar    Donem
------------  -------  -------
proje9-butce  20.0     Monthly
```

## Kubernetes

### kubectl get nodes -o wide

```
NAME                                STATUS   ROLES    AGE   VERSION   INTERNAL-IP   EXTERNAL-IP   OS-IMAGE             KERNEL-VERSION             CONTAINER-RUNTIME
aks-nodepool1-30165779-vmss000000   Ready    <none>   33m   v1.36.6   10.224.0.4    <none>        Ubuntu 24.04.5 LTS   6.8.0-1074-azure (amd64)   containerd://2.3.7-6
aks-nodepool1-30165779-vmss000001   Ready    <none>   33m   v1.36.6   10.224.0.5    <none>        Ubuntu 24.04.5 LTS   6.8.0-1074-azure (amd64)   containerd://2.3.7-6
```

### kubectl get svc -n traefik

```
NAME      TYPE           CLUSTER-IP    EXTERNAL-IP    PORT(S)        AGE
traefik   LoadBalancer   10.0.66.205   4.225.41.192   80:32160/TCP   29m
```

### kubectl -n argocd get applications

```
NAME             SYNC STATUS   HEALTH STATUS
demo-bluegreen   Synced        Healthy
demo-canary      Synced        Healthy
```

### kubectl get pods -n demo-canary -o wide

```
NAME                        READY   STATUS    RESTARTS   AGE   IP             NODE                                NOMINATED NODE   READINESS GATES
demo-api-7cc7fdb868-4fl8l   1/1     Running   0          19m   10.244.1.143   aks-nodepool1-30165779-vmss000000   <none>           <none>
demo-api-7cc7fdb868-5w5kf   1/1     Running   0          15m   10.244.0.106   aks-nodepool1-30165779-vmss000001   <none>           <none>
demo-api-7cc7fdb868-9hnrf   1/1     Running   0          15m   10.244.0.33    aks-nodepool1-30165779-vmss000001   <none>           <none>
demo-api-7cc7fdb868-wxfh9   1/1     Running   0          17m   10.244.1.157   aks-nodepool1-30165779-vmss000000   <none>           <none>
```

### kubectl get pods -n demo-bluegreen -o wide

```
NAME                                                      READY   STATUS      RESTARTS   AGE   IP             NODE                                NOMINATED NODE   READINESS GATES
996164d7-a2ff-4d02-bf3d-ac90b3d9ccd7.smoke-test.1-8pl4z   0/1     Completed   0          19m   10.244.1.28    aks-nodepool1-30165779-vmss000000   <none>           <none>
demo-api-78b89f9bb7-2r6qk                                 1/1     Running     0          20m   10.244.1.72    aks-nodepool1-30165779-vmss000000   <none>           <none>
demo-api-78b89f9bb7-5x8sr                                 1/1     Running     0          20m   10.244.1.227   aks-nodepool1-30165779-vmss000000   <none>           <none>
demo-api-78b89f9bb7-gqgnn                                 1/1     Running     0          20m   10.244.0.68    aks-nodepool1-30165779-vmss000001   <none>           <none>
demo-api-78b89f9bb7-w99nw                                 1/1     Running     0          20m   10.244.0.95    aks-nodepool1-30165779-vmss000001   <none>           <none>
ec09c9f9-c0bd-467c-b581-12fa2d9bdf96.smoke-test.1-xzdh4   0/1     Error       0          10m   10.244.1.221   aks-nodepool1-30165779-vmss000000   <none>           <none>
```

### kubectl argo rollouts get rollout demo-api -n demo-canary

```
Name:            demo-api
Namespace:       demo-canary
Status:          ✔ Healthy
Strategy:        Canary
  Step:          6/6
  SetWeight:     100
  ActualWeight:  100
Images:          proje9acr231118062.azurecr.io/demo-api:198863b (stable)
Replicas:
  Desired:       4
  Current:       4
  Updated:       4
  Ready:         4
  Available:     4

NAME                                  KIND         STATUS        AGE  INFO
⟳ demo-api                            Rollout      ✔ Healthy     24m  
├──# revision:4                                                       
│  └──⧉ demo-api-7cc7fdb868           ReplicaSet   ✔ Healthy     20m  stable
│     ├──□ demo-api-7cc7fdb868-4fl8l  Pod          ✔ Running     20m  ready:1/1
│     ├──□ demo-api-7cc7fdb868-wxfh9  Pod          ✔ Running     17m  ready:1/1
│     ├──□ demo-api-7cc7fdb868-5w5kf  Pod          ✔ Running     15m  ready:1/1
│     └──□ demo-api-7cc7fdb868-9hnrf  Pod          ✔ Running     15m  ready:1/1
├──# revision:3                                                       
│  ├──⧉ demo-api-7ccf6654ff           ReplicaSet   • ScaledDown  13m  delay:passed
│  └──α demo-api-7ccf6654ff-3         AnalysisRun  ✖ Failed      13m  ✔ 2,✖ 2
├──# revision:2                                                       
│  └──α demo-api-7cc7fdb868-2         AnalysisRun  ✔ Successful  19m  ✔ 20
└──# revision:1                                                       
   └──⧉ demo-api-54c5798d6            ReplicaSet   • ScaledDown  24m  
```

### kubectl argo rollouts get rollout demo-api -n demo-bluegreen

```
Name:            demo-api
Namespace:       demo-bluegreen
Status:          ✔ Healthy
Strategy:        BlueGreen
Images:          proje9acr231118062.azurecr.io/demo-api:198863b (stable, active)
Replicas:
  Desired:       4
  Current:       4
  Updated:       4
  Ready:         4
  Available:     4

NAME                                                          KIND         STATUS        AGE  INFO
⟳ demo-api                                                    Rollout      ✔ Healthy     24m  
├──# revision:4                                                                               
│  └──⧉ demo-api-78b89f9bb7                                   ReplicaSet   ✔ Healthy     20m  stable,active
│     ├──□ demo-api-78b89f9bb7-2r6qk                          Pod          ✔ Running     20m  ready:1/1
│     ├──□ demo-api-78b89f9bb7-5x8sr                          Pod          ✔ Running     20m  ready:1/1
│     ├──□ demo-api-78b89f9bb7-gqgnn                          Pod          ✔ Running     20m  ready:1/1
│     └──□ demo-api-78b89f9bb7-w99nw                          Pod          ✔ Running     20m  ready:1/1
├──# revision:3                                                                               
│  ├──⧉ demo-api-558cc44d84                                   ReplicaSet   • ScaledDown  10m  delay:passed
│  └──α demo-api-558cc44d84-3-pre                             AnalysisRun  ✖ Failed      10m  ✖ 1
│     └──⊞ ec09c9f9-c0bd-467c-b581-12fa2d9bdf96.smoke-test.1  Job          ✖ Failed      10m  
├──# revision:2                                                                               
│  ├──α demo-api-78b89f9bb7-2-pre                             AnalysisRun  ✔ Successful  19m  ✔ 1
│  │  └──⊞ 996164d7-a2ff-4d02-bf3d-ac90b3d9ccd7.smoke-test.1  Job          ✔ Successful  19m  
│  └──α demo-api-78b89f9bb7-2-post                            AnalysisRun  ✔ Successful  19m  ✔ 4
└──# revision:1                                                                               
   └──⧉ demo-api-7d5b9dc84f                                   ReplicaSet   • ScaledDown  24m  
```

### kubectl get analysisrun -A --sort-by=.metadata.creationTimestamp

```
NAMESPACE        NAME                         STATUS       AGE
demo-bluegreen   demo-api-78b89f9bb7-2-pre    Successful   19m
demo-canary      demo-api-7cc7fdb868-2        Successful   19m
demo-bluegreen   demo-api-78b89f9bb7-2-post   Successful   19m
demo-canary      demo-api-7ccf6654ff-3        Failed       13m
demo-bluegreen   demo-api-558cc44d84-3-pre    Failed       10m
```

### kubectl get ns demo-canary demo-bluegreen --show-labels

```
NAME             STATUS   AGE   LABELS
demo-canary      Active   24m   kubernetes.io/metadata.name=demo-canary,pod-security.kubernetes.io/enforce=restricted
demo-bluegreen   Active   24m   kubernetes.io/metadata.name=demo-bluegreen,pod-security.kubernetes.io/enforce=restricted
```

## Silme (18 Aralık 2026, 16:47 TSİ)

### ./scripts/99-sil.sh

```
'rg-proje9' kaynak grubu ve içindeki HER ŞEY silinecek. Emin misiniz? (evet/hayir) evet
Kalan kaynak grupları (proje9 / MC_ ile başlayan bir şey kalmamalı):
NetworkWatcherRG
```
